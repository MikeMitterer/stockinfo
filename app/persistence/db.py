"""SQLite-Anbindung und Schema-Initialisierung.

Kapselt Verbindungsaufbau und Schema. Laufzeitwege lesen und schreiben über
die SQLModel-Modelle (`repository.py`, `detail_store.py`), nicht hierher.

**Warum hier rohes SQL bleibt:** DDL (`CREATE TABLE`, Indizes, `PRAGMA
user_version`) ist die eine Schemaquelle; die Modelle bilden sie nur ab.

Den Umzug älterer Datenbanken macht `migration_run.py`.
"""

import sqlite3
import uuid
from pathlib import Path

from app.persistence.migration import IDENTITY_CHECK, REQUIRED_COLUMNS

# Schema — instruments (langsam veränderliche Metadaten) + quotes (Zeitreihe).
_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS instruments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    isin            TEXT UNIQUE,
    symbol          TEXT NOT NULL,
    -- Die kanonische Identität ist **Pflicht** (T-21 Teil 3, `#2b2`) — seit
    -- T-31 aber je **Form** verschieden, weil nicht jedes Papier an einer
    -- Börse gehandelt wird: Eine Coin hat keinen MIC, eine OTC-Anleihe keinen
    -- Ticker. Was „vollständig" heißt, sagt darum der `CHECK` am Tabellenende;
    -- er verlangt je `kind` die Felder dieser Form **und schließt die der
    -- anderen aus**. Halbe wie doppelte Identitäten bleiben unmöglich.
    --
    -- `NOT NULL` an den Spalten wäre dafür das falsche Werkzeug: Es gälte für
    -- alle Formen zugleich und verböte gerade die, für die dieses Ticket da
    -- ist.
    kind            TEXT NOT NULL DEFAULT 'listed',
    ticker          TEXT,
    mic             TEXT,
    base            TEXT,
    quote_currency  TEXT,
    index_symbol    TEXT,
    -- Opake UUID, bei Anlage einmal erzeugt und nicht aus ticker, mic, ISIN
    -- oder dem lokalen Schlüssel abgeleitet (Vertrag in T-24).
    listing_id      TEXT,
    exchange        TEXT,
    name            TEXT,
    type            TEXT,
    currency        TEXT,
    provider        TEXT,
    ter             REAL,
    replication     TEXT,
    fund_size       REAL,
    volatility      REAL,
    accumulating    INTEGER,
    fund_domicile   TEXT,
    fund_currency   TEXT,
    source          TEXT,
    first_seen      TEXT NOT NULL,
    meta_fetched_at TEXT,
    {IDENTITY_CHECK}
);

CREATE TABLE IF NOT EXISTS quotes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id INTEGER NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
    price         REAL NOT NULL,
    quote_time    TEXT NOT NULL,
    volume        INTEGER,
    currency      TEXT,
    fetched_at    TEXT NOT NULL,
    UNIQUE (instrument_id, quote_time)
);

CREATE INDEX IF NOT EXISTS idx_quotes_instrument_time
    ON quotes (instrument_id, quote_time DESC);

CREATE TABLE IF NOT EXISTS daily_closes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    instrument_id INTEGER NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
    date          TEXT NOT NULL,
    close         REAL NOT NULL,
    currency      TEXT,
    UNIQUE (instrument_id, date)
);

CREATE INDEX IF NOT EXISTS idx_daily_instrument_date
    ON daily_closes (instrument_id, date);

CREATE TABLE IF NOT EXISTS daily_meta (
    instrument_id INTEGER PRIMARY KEY REFERENCES instruments(id) ON DELETE CASCADE,
    fetched_from  TEXT,
    fetched_to    TEXT
);

-- Von Hand nachgetragene Kennzahlen.
--
-- Bewusst eine eigene Tabelle statt zusätzlicher Spalten in `instruments`:
-- Der Hintergrund-Refresh schreibt dort bei jeder Runde, und ein manueller
-- Wert, der in derselben Zeile steht, wäre eine Zeile vom nächsten Upsert
-- entfernt. Getrennt kann der Refresh nichts überschreiben, was er nicht kennt.
--
-- NULL heißt „nicht gepflegt" — nicht „0" und nicht „nein".
CREATE TABLE IF NOT EXISTS instrument_overrides (
    instrument_id INTEGER PRIMARY KEY REFERENCES instruments(id) ON DELETE CASCADE,
    ter           REAL,
    volatility    REAL,
    accumulating  INTEGER,
    provider      TEXT,
    replication   TEXT,
    fund_size     REAL,
    fund_domicile TEXT,
    fund_currency TEXT,
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fx_rates (
    base       TEXT NOT NULL,
    quote      TEXT NOT NULL,
    rate       REAL NOT NULL,
    quote_time TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    -- Wer den Kurs geliefert hat. Ohne diese Spalte war die Herkunft nach dem
    -- ersten Cache-Treffer verloren, und `_from_cache` setzte ersatzweise
    -- `"cache"` ein — eine Angabe, die `cached: true` schon macht, und die
    -- den eigentlichen Lieferanten verschwieg (Codex, T-36 Runde 3).
    source     TEXT,
    PRIMARY KEY (base, quote)
);

-- Frühere Wechselkurse, je Paar die ganze Reihe als JSON in einer Zeile: Sie
-- wird nur als Ganzes geladen, gelesen und ersetzt.
CREATE TABLE IF NOT EXISTS fx_series (
    base       TEXT NOT NULL,
    quote      TEXT NOT NULL,
    series     TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    source     TEXT,
    PRIMARY KEY (base, quote)
);

-- Was die Datenbank über sich selbst weiß — damit eine Sicherung ohne
-- Manifest zuordenbar bleibt. Was hier steht, beschreibt die Datei, nicht
-- ihren Inhalt.
CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

# Die Detailtabellen: Quellenwerte und manuelle Eingaben je Feld.
_DETAIL_SCHEMA = """
CREATE TABLE IF NOT EXISTS detail_values (
    instrument_id INTEGER NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
    field TEXT NOT NULL,
    source TEXT NOT NULL,
    value TEXT NOT NULL,
    currency TEXT,
    as_of TEXT,
    PRIMARY KEY (instrument_id, field, source)
);
CREATE TABLE IF NOT EXISTS detail_overrides (
    instrument_id INTEGER NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
    field TEXT NOT NULL,
    value TEXT NOT NULL,
    currency TEXT,
    as_of TEXT,
    PRIMARY KEY (instrument_id, field)
);
"""

SCHEMA_VERSION = 3
"""Die Form dieses Schemas — als **Zahl**, die nur wächst.

`schema_outdated()` prüft die Form *strukturell* und beantwortet „ist hier
etwas nachzuholen?". Die Gegenrichtung — **„ist diese Datei neuer als ich?"** —
kann es nicht beantworten. Genau die entscheidet, ob eine Sicherung überhaupt
lesbar ist, und sie duldet später kein `force`: Eine höhere Nummer heißt, dass
die App die Datei nicht lesen *kann*.

`VACUUM INTO` trägt den Wert in die Kopie mit; jede Sicherung erklärt ihr
Schema damit selbst und ist nicht auf ihr Manifest angewiesen.
"""


def get_connection(database_path: str) -> sqlite3.Connection:
    """Öffnet eine SQLite-Verbindung und legt das Zielverzeichnis bei Bedarf an.

    Args:
        database_path: Pfad zur SQLite-Datei (z.B. 'data/stockinfo.db').

    Returns:
        Verbindung mit Row-Factory (Zugriff per Spaltenname), aktivierten
        Foreign-Keys und WAL-Modus (Request-Threadpool und Scheduler schreiben
        parallel).
    """
    Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=10.0, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    configure_connection(connection)
    return connection


def connect_read_only(database_file: str | Path) -> sqlite3.Connection:
    """Öffnet eine Datei nur lesend, etwa eine Sicherung.

    **Als URI aus `as_uri()`, nicht aus Text.** In `file:{pfad}?mode=ro`
    beendete ein `?` oder `#` im Verzeichnisnamen den Pfad vorzeitig, und
    SQLite öffnete eine andere Datei.
    """
    return sqlite3.connect(f"{Path(database_file).resolve().as_uri()}?mode=ro", uri=True)


def configure_connection(connection: sqlite3.Connection) -> None:
    """Setzt die PRAGMAs, die jede Verbindung braucht — rohe wie ORM-Verbindungen.

    Foreign-Keys trägt das `ON DELETE CASCADE` beim Löschen eines Instruments;
    WAL und Wartezeit erlauben, dass Request-Threadpool und Scheduler parallel
    schreiben.
    """
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    connection.execute("PRAGMA busy_timeout = 10000")


def is_fresh_database(database_path: str | Path) -> bool:
    """Ob die Datenbank neu ist: Die Datei fehlt oder ist leer.

    Vor `init_db` fragen — danach existiert die Datei immer.

    Args:
        database_path: Pfad zur SQLite-Datei.
    """
    path = Path(database_path)
    return not path.exists() or path.stat().st_size == 0


def init_db(database_path: str) -> bool:
    """Erstellt das Schema und sagt, ob ein Identitäts-Umzug **aussteht**.

    **Der Bestand wird hier nicht angefasst.** Bis T-21 Teil 3 zerlegte diese
    Funktion die Altzeilen gleich mit — im FastAPI-Lifespan, also bevor die App
    den ersten Request bedient. Seit die Migration Zeilen auch **ablehnt**,
    geht das nicht mehr: Ein UI, das erst nach dem Lifespan erreichbar wird,
    könnte niemanden mehr warnen, und der Benutzer stünde vor einem Bestand,
    aus dem etwas fehlt.

    Ergänzt werden deshalb nur Dinge, die nichts verwerfen: das Grundschema
    und nachgetragene Metadatenspalten. Was danach mit den Daten geschieht und
    ob etwas aussteht, entscheidet `migration_run.settle_migration`.

    Args:
        database_path: Pfad zur SQLite-Datei.

    Returns:
        ``True``, wenn ein Umzug aussteht, **bei dem etwas verloren geht** —
        dann gehört der Dienst in den Pending-Zustand.
    """
    # Lokal: `migration_run` holt Verbindung und Indizes aus diesem Modul.
    from app.persistence.migration_run import add_later_columns, settle_migration

    connection = get_connection(database_path)
    try:
        connection.executescript(_SCHEMA)
        add_later_columns(connection)
        connection.executescript(_DETAIL_SCHEMA)
        connection.execute(
            "INSERT OR IGNORE INTO meta(key,value) VALUES ('details_generation_id',?)",
            (str(uuid.uuid4()),),
        )
        _create_identity_indices(connection)
        # Erst wenn das Schema wirklich steht: Die Nummer ist eine Zusage an
        # eine spätere Wiederherstellung.
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        connection.commit()
    finally:
        connection.close()
    return settle_migration(database_path)


# Die Indizes der kanonischen Identität — als **einzelne** Anweisungen.
#
# Sie stehen **nicht** im Grundschema, und das ist kein Versehen: Auf einer
# Alt-Datenbank lässt `CREATE TABLE IF NOT EXISTS` die alte Tabelle stehen,
# und ein `CREATE INDEX ... (ticker, mic)` bräche dann mit „no such column".
# Der Start einer noch nicht umgezogenen Installation wäre damit unmöglich —
# das genaue Gegenteil von „erkennen statt ausführen".
#
# Nach dem Tabellen-Neuaufbau müssen sie ohnehin neu entstehen: Ein `DROP
# TABLE` nimmt sie mit, und `PRAGMA table_info` kennt `UNIQUE` gar nicht.
#
# **Warum kein Script.** Hier stand ein `executescript`, und das setzt vor dem
# Ausführen ein `COMMIT` ab. Innerhalb von `run_migration` beendete es damit
# die offene Transaktion: Ein Fehler beim letzten Index ließ Identitäten,
# Berichtstabelle und gehärtetes Schema dauerhaft zurück, obwohl die Funktion
# „alles oder nichts" zusagt.
#
# Derselbe Fehler war in `app/persistence/migration.py` bereits gefunden, behoben und im
# Kommentar festgehalten — und hier zwei Stunden später wieder eingebaut
# (Codex, Runde 30). Eine Liste statt eines Scripts macht ihn unmöglich.
#
# **Je Form ein partieller Index — und zwei globale daneben** (T-31). Der
# `(ticker, mic)`-Index liefe für alle anderen Formen leer, weil beide Spalten
# dort `NULL` sind und SQLite `NULL` nie als gleich ansieht. Je Form einer
# schließt die Lücke.
#
# Die beiden globalen Zusagen bleiben trotzdem stehen, und das ist kein
# Versehen:
#
# * `isin` ist über **alle** Formen eindeutig. Ein partieller Index nur für
#   `isin_only` ließe dieselbe ISIN einmal als `listed` und einmal als
#   `isin_only` zu — zwei Zeilen für dasselbe Papier, in zwei Identitätsformen.
# * `listing_id` ist die opake Kennung der Zeile und von `kind` unabhängig.
IDENTITY_INDICES = (
    "DROP INDEX IF EXISTS idx_instruments_symbol",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_instruments_ticker_mic "
    "ON instruments (ticker, mic) WHERE kind = 'listed'",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_instruments_pair "
    "ON instruments (base, quote_currency) WHERE kind = 'pair'",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_instruments_index_symbol "
    "ON instruments (index_symbol) WHERE kind = 'index'",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_instruments_listing_id "
    "ON instruments (listing_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_instruments_isin "
    "ON instruments (isin)",
)


def _create_identity_indices(connection: sqlite3.Connection) -> None:
    """Legt die Identitätsindizes an — **nur**, wenn die Spalten da sind.

    Auf einer frischen Installation trägt `instruments` sie vom ersten Moment
    an; auf einer Alt-Datenbank kommen sie erst mit dem bestätigten Umzug, und
    bis dahin gibt es nichts zu indizieren.

    Args:
        connection: Offene Verbindung.
    """
    columns = {
        row["name"] for row in connection.execute("PRAGMA table_info(instruments)")
    }
    if columns >= REQUIRED_COLUMNS:
        for statement in IDENTITY_INDICES:
            connection.execute(statement)
