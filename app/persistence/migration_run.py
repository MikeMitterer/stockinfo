"""Der Datenumzug an der Datenbankdatei — vorrechnen, ausführen, Bericht lesen.

`migration.py` enthält die Regeln und arbeitet auf einer offenen Verbindung.
Dieses Modul öffnet die Datenbank, hält die Transaktion und führt Duplikate
zusammen. Verbindung und Schema stehen in `db.py`.

**Warum hier rohes SQL bleibt:** Der Umzug arbeitet auf Datenbanken, deren Form
die Modelle gerade **nicht** abbilden — fehlende Spalten, alte Tabellen —, und
muss in einer Transaktion mit dem Schema laufen.
"""

import sqlite3
import uuid
from datetime import datetime, timezone

import structlog
from sqlalchemy import inspect, select
from sqlmodel import col

from app.models import OVERRIDE_FIELDS
from app.persistence.db import IDENTITY_INDICES, get_connection
from app.persistence.detail_store import migrate_legacy_values
from app.persistence.migration import (
    IDENTITY_COLUMN_TYPES,
    MigrationPlan,
    add_missing_columns,
    apply_migration,
    harden_identity_schema,
    plan_migration,
    remove_orphaned_rows,
)
from app.persistence.session import fetch_all, open_session
from app.persistence.tables import MigrationRejectionRecord, table_of

logger = structlog.get_logger()


def settle_migration(database_path: str) -> bool:
    """Erledigt den verlustlosen Teil des Umzugs und sagt, ob einer **aussteht**.

    Läuft bei jedem Start, nachdem das Schema steht.

    **Verlustlos wird ohne Rückfrage erledigt.** Fehlen nur Spalten oder
    Zuordnungen und geht dabei nichts verloren, läuft der Umzug hier durch: Es
    gibt nichts zu warnen, und eine Bestätigung für nichts wäre bloß eine
    Hürde. Die Zustimmung schützt vor **Datenverlust**, nicht vor Schemaarbeit.

    Die eine Ausnahme sind Zeilen, deren Instrument es nicht mehr gibt
    (`remove_orphaned_rows`). Keine Oberfläche zeigt sie, und ein neues
    Instrument mit derselben Nummer erbte sie sonst.

    Args:
        database_path: Pfad zur SQLite-Datei.

    Returns:
        ``True``, wenn ein Umzug aussteht, **bei dem etwas verloren geht**.
    """
    connection = get_connection(database_path)
    try:
        remove_orphaned_rows(connection)
        connection.commit()
    finally:
        connection.close()
    # Vor der Vorschau: Der Umzug führt Duplikate zusammen und nimmt dabei
    # die Detailwerte mit — sie müssen dann schon übernommen sein.
    with open_session(database_path, immediate=True) as session:
        migrate_legacy_values(session)

    plan = preview_migration(database_path)
    if plan.needs_confirmation:
        return True

    if plan.needs_migration:
        # Verlustlos: Spalten, Zuordnungen, Härtung — nichts davon kostet den
        # Benutzer etwas, also fragt hier auch niemand.
        logger.info(
            "migration_lossless",
            migrated=len(plan.migrated),
            schema_outdated=plan.schema_outdated,
        )
        run_migration(database_path, rejected_at=_now())
    return False


def _now() -> str:
    """Der aktuelle Zeitpunkt als ISO-8601-String."""
    return datetime.now(timezone.utc).isoformat()


def preview_migration(database_path: str) -> MigrationPlan:
    """Rechnet den Umzug vor, ohne die Datenbank zu ändern (Phase 1).

    Args:
        database_path: Pfad zur SQLite-Datei.

    Returns:
        Der Plan mit umziehenden, unveränderten und abgelehnten Zeilen.
    """
    connection = get_connection(database_path)
    try:
        return plan_migration(connection)
    finally:
        connection.close()


def stored_rejections(database_path: str) -> list[dict[str, object]] | None:
    """Liest den gespeicherten Umzugsbericht.

    Args:
        database_path: Pfad zur SQLite-Datei.

    Returns:
        Die abgelehnten Instrumente nach Symbol sortiert, je als einfaches
        Mapping aller Spalten von `migration_rejections`; ``None``, wenn noch
        nie ein Umzug lief. Welche Felder davon nach außen gehen, entscheidet
        das REST-Modell `RejectedInstrument` — eine zweite Feldliste hier
        liefe neben ihm auseinander.
    """
    report = table_of(MigrationRejectionRecord)
    with open_session(database_path) as session:
        if not inspect(session.connection()).has_table(report.name):
            return None
        return fetch_all(session, select(report).order_by(col(MigrationRejectionRecord.symbol)))


def run_migration(database_path: str, rejected_at: str) -> MigrationPlan:
    """Führt den bestätigten Umzug aus — Phase 2, **alles oder nichts**.

    Aufgerufen nach der ausdrücklichen Bestätigung des Benutzers; beim Start nur
    für einen Umzug, der nichts verwirft (`settle_migration`).

    `PRAGMA foreign_keys` steht **vor** der Transaktion: SQLite ignoriert das
    PRAGMA innerhalb einer, und der Tabellen-Neuaufbau in
    `harden_identity_schema` kopiert `instruments` um — mit eingeschalteten
    Fremdschlüsseln nähme er die Kurszeilen mit.

    Args:
        database_path: Pfad zur SQLite-Datei.
        rejected_at: Zeitstempel für die Berichtseinträge (ISO-8601).

    Returns:
        Die Bilanz des Laufs — dieselbe, die die Vorschau gezeigt hat.
    """
    connection = get_connection(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute("BEGIN")
        plan = apply_migration(connection, rejected_at)
        _assign_listing_ids(connection)
        _dedupe_symbols(connection)
        harden_identity_schema(connection)
        for statement in IDENTITY_INDICES:
            connection.execute(statement)
        connection.commit()
        return plan
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.close()


def _assign_listing_ids(connection: sqlite3.Connection) -> None:
    """Vergibt jeder Zeile ihre `listing_id`, die noch keine hat.

    Args:
        connection: Offene Verbindung innerhalb der Transaktion.
    """
    for row in connection.execute(
        "SELECT id FROM instruments WHERE listing_id IS NULL"
    ).fetchall():
        connection.execute(
            "UPDATE instruments SET listing_id = ? WHERE id = ?",
            (str(uuid.uuid4()), row["id"]),
        )


def add_later_columns(connection: sqlite3.Connection) -> None:
    """Ergänzt fehlende Spalten in bestehenden Datenbanken (idempotent)."""
    add_missing_columns(
        connection,
        "instruments",
        (
            ("volatility", "REAL"),
            ("accumulating", "INTEGER"),
            ("fund_domicile", "TEXT"),
            ("fund_currency", "TEXT"),
            # Woher die Kennzahlen stammen ('yfinance' bzw. 'yfinance+justetf').
            # Der Detailbereich nennt das; ohne Nachzug bliebe die Angabe auf jeder
            # bestehenden Datenbank für immer leer.
            ("source", "TEXT"),
            # Die Identitätsform und ihre Felder. Den `CHECK` dazu setzt erst der
            # Tabellen-Neuaufbau in `harden_identity_schema`; die Spalten kommen
            # vorher, damit eine ältere Datenbank bis dahin lesbar bleibt.
            *IDENTITY_COLUMN_TYPES,
        ),
    )
    # Die Herkunft eines Wechselkurses. Bestehende Datenbanken haben die
    # Spalte nicht; ohne Nachzug bliebe die Angabe dort für immer leer.
    add_missing_columns(connection, "fx_rates", (("source", "TEXT"),))
    # Die Override-Tabelle wuchs mit: Nachgetragen wird jetzt alles, was
    # justETF beisteuert — nicht mehr nur die drei aus T-09.
    add_missing_columns(
        connection,
        "instrument_overrides",
        (
            ("provider", "TEXT"),
            ("replication", "TEXT"),
            ("fund_size", "REAL"),
            ("fund_domicile", "TEXT"),
            ("fund_currency", "TEXT"),
        ),
    )


def _merge_overrides(
    connection: sqlite3.Connection, keeper_id: int, duplicate_id: int
) -> None:
    """Zieht die von Hand gepflegten Kennzahlen eines Duplikats auf den Keeper.

    Zusammengeführt wird **feldweise**, nicht zeilenweise: Was am Keeper steht,
    bleibt stehen; wo er eine Lücke hat, füllt das Duplikat sie. So geht kein
    einziger Wert verloren, und bei einem echten Konflikt behält die Zeile mit
    der ISIN das letzte Wort — sie ist die kanonische.

    Args:
        connection: Offene Verbindung.
        keeper_id: Instrument, das bestehen bleibt.
        duplicate_id: Instrument, das gleich gelöscht wird.
    """
    duplicate = connection.execute(
        "SELECT * FROM instrument_overrides WHERE instrument_id = ?", (duplicate_id,)
    ).fetchone()
    if duplicate is None:
        return

    keeper = connection.execute(
        "SELECT * FROM instrument_overrides WHERE instrument_id = ?", (keeper_id,)
    ).fetchone()
    if keeper is None:
        connection.execute(
            "UPDATE instrument_overrides SET instrument_id = ? WHERE instrument_id = ?",
            (keeper_id, duplicate_id),
        )
        return

    merged = [
        keeper[field] if keeper[field] is not None else duplicate[field]
        for field in OVERRIDE_FIELDS
    ]
    assignments = ", ".join(f"{field} = ?" for field in OVERRIDE_FIELDS)
    connection.execute(
        f"UPDATE instrument_overrides SET {assignments}, updated_at = ? "
        "WHERE instrument_id = ?",
        [*merged, max(keeper["updated_at"], duplicate["updated_at"]), keeper_id],
    )
    connection.execute(
        "DELETE FROM instrument_overrides WHERE instrument_id = ?", (duplicate_id,)
    )


def _merge_daily_meta(
    connection: sqlite3.Connection, keeper_id: int, duplicate_id: int
) -> None:
    """Zieht das Daily-Wasserzeichen eines Duplikats auf den Keeper.

    Das Wasserzeichen sagt „diese Spanne ist geholt". Zwei Spannen werden
    deshalb **nur bei Überlappung** zu einer zusammengezogen: Läge dazwischen
    eine Lücke, behauptete der zusammengefasste Bereich, Tage seien geholt
    worden, die niemand geholt hat — und der nächste Abgleich überspränge sie
    für immer. Ohne Überlappung bleibt die Spanne des Keepers stehen; im
    schlimmsten Fall wird einmal zu viel geholt, und das ist folgenlos.

    Args:
        connection: Offene Verbindung.
        keeper_id: Instrument, das bestehen bleibt.
        duplicate_id: Instrument, das gleich gelöscht wird.
    """
    duplicate = connection.execute(
        "SELECT * FROM daily_meta WHERE instrument_id = ?", (duplicate_id,)
    ).fetchone()
    if duplicate is None:
        return

    keeper = connection.execute(
        "SELECT * FROM daily_meta WHERE instrument_id = ?", (keeper_id,)
    ).fetchone()
    if keeper is None:
        connection.execute(
            "UPDATE daily_meta SET instrument_id = ? WHERE instrument_id = ?",
            (keeper_id, duplicate_id),
        )
        return

    if _ranges_overlap(keeper, duplicate):
        connection.execute(
            "UPDATE daily_meta SET fetched_from = ?, fetched_to = ? "
            "WHERE instrument_id = ?",
            (
                min(keeper["fetched_from"], duplicate["fetched_from"]),
                max(keeper["fetched_to"], duplicate["fetched_to"]),
                keeper_id,
            ),
        )
    connection.execute(
        "DELETE FROM daily_meta WHERE instrument_id = ?", (duplicate_id,)
    )


def _ranges_overlap(left: sqlite3.Row, right: sqlite3.Row) -> bool:
    """Überlappen sich zwei Daily-Spannen?

    ISO-Datumsstrings vergleichen sich lexikografisch richtig, ein Parsen ist
    also nicht nötig. Fehlt an einer Zeile eine Grenze, ist ihre Spanne nicht
    bestimmbar — dann wird nicht zusammengezogen.

    Args:
        left: Zeile aus `daily_meta`.
        right: Zeile aus `daily_meta`.

    Returns:
        ``True`` wenn sich beide Spannen berühren oder überschneiden.
    """
    bounds = (
        left["fetched_from"], left["fetched_to"],
        right["fetched_from"], right["fetched_to"],
    )
    if any(bound is None for bound in bounds):
        return False
    return max(bounds[0], bounds[2]) <= min(bounds[1], bounds[3])


def _dedupe_symbols(connection: sqlite3.Connection) -> None:
    """Führt **gleiche** Instrumente zusammen (Zeile mit ISIN gewinnt).

    Duplikate konnten vor dem UNIQUE-Index durch parallele Erst-Requests
    entstehen. Kurs-Historie und Tages-Schlusskurse werden auf das verbleibende
    Instrument umgehängt; Kollisionen (gleicher Zeitpunkt/Tag) verfallen mit
    dem gelöschten Duplikat.

    **Gleiches Symbol ist seit T-21 kein Identitätsnachweis.** Die
    Eindeutigkeit liegt auf `(ticker, mic)`, und sobald `US` in `XNYS` und
    `XNAS` zerfällt, tragen zwei verschiedene Listings dasselbe Symbol.

    Zusammengeführt wird deshalb **nur bei bewiesener Gleichheit**: dieselbe
    aufgelöste `(ticker, mic)`. Alles andere bleibt stehen — auch zwei
    unaufgelöste Zeilen mit demselben Symbol. Die wären früher zusammengefasst
    worden, „weil das der alte Fall aus parallelen Erst-Requests ist"; genau
    das ist aber die Vermutung, die diese Migration nicht anstellen darf. Zwei
    offene Zeilen mit demselben Symbol können zwei verschiedene Papiere sein,
    und ihre ISINs sagen es oft sogar.

    Nötig ist das Zusammenführen ohnehin nicht mehr: Es gab die Funktion, weil
    der `UNIQUE`-Index auf `symbol` sonst nicht anzulegen war. Diesen Index
    gibt es nicht mehr.

    **Alles Abhängige muss mitwandern.** Umgehängt wurden lange nur `quotes`
    und `daily_closes` — `daily_meta` und `instrument_overrides` blieben am
    Duplikat und verschwanden mit ihm durch `ON DELETE CASCADE`. Damit gingen
    ausgerechnet die Daten verloren, die niemand wiederbeschaffen kann: von
    Hand gepflegte Kennzahlen. Die beiden Tabellen tragen je eine eigene
    Merge-Regel, siehe `_merge_overrides` und `_merge_daily_meta`.
    """
    # Gruppiert wird ausschließlich über die aufgelöste Identität. Zeilen ohne
    # sie fallen durch das `WHERE` und bleiben unangetastet.
    identity = "ticker || '|' || mic"
    duplicated = connection.execute(
        f"SELECT {identity} AS identity FROM instruments "
        "WHERE ticker IS NOT NULL AND mic IS NOT NULL "
        f"GROUP BY {identity} HAVING COUNT(*) > 1"
    ).fetchall()
    for row in duplicated:
        identity_value = row["identity"]
        keeper = connection.execute(
            f"SELECT id, symbol FROM instruments WHERE {identity} = ? "
            "ORDER BY (isin IS NULL), id LIMIT 1",
            (identity_value,),
        ).fetchone()
        symbol = keeper["symbol"]
        duplicates = connection.execute(
            f"SELECT id FROM instruments WHERE {identity} = ? AND id != ?",
            (identity_value, keeper["id"]),
        ).fetchall()
        for duplicate in duplicates:
            for table in ("quotes", "daily_closes"):
                connection.execute(
                    f"UPDATE OR IGNORE {table} SET instrument_id = ? "
                    "WHERE instrument_id = ?",
                    (keeper["id"], duplicate["id"]),
                )
            for table, columns in (
                ('detail_values', 'field,source,value,currency,as_of'),
                ('detail_overrides', 'field,value,currency,as_of'),
            ):
                connection.execute(
                    f'INSERT OR IGNORE INTO {table}(instrument_id,{columns}) '
                    f'SELECT ?,{columns} FROM {table} WHERE instrument_id=?',
                    (keeper['id'], duplicate['id']),
                )
                connection.execute(f'DELETE FROM {table} WHERE instrument_id=?', (duplicate['id'],))
            _merge_overrides(connection, keeper["id"], duplicate["id"])
            _merge_daily_meta(connection, keeper["id"], duplicate["id"])
            connection.execute(
                "DELETE FROM instruments WHERE id = ?", (duplicate["id"],)
            )
        logger.warning(
            "duplicate_symbol_merged", symbol=symbol, kept_id=keeper["id"]
        )
