"""Tests für das SQLite-Repository (temporäre DB, kein Netz)."""

import threading
from pathlib import Path

import pytest

from app.models import ListedIdentityOut, QuoteResponse
from app.persistence.db import init_db
from app.persistence.quote_store import SavedQuote
from app.persistence.repository import (
    IdentityConflictError,
    IncompleteIdentityError,
    QuoteRepository,
)


@pytest.fixture
def repo(tmp_path: Path) -> QuoteRepository:
    """Repository auf einer frisch initialisierten temporären DB."""
    db_path = str(tmp_path / "test.db")
    init_db(db_path)
    return QuoteRepository(db_path)


def _quote(price: float, quote_time: str, fetched_at: str) -> QuoteResponse:
    return QuoteResponse(
        symbol="VGWL.DE",
        identity=ListedIdentityOut(ticker="VGWL", mic="XETR", isin="IE00B3RBWM25"),
        exchange="Xetra",
        name="Vanguard FTSE All-World",
        type="etf",
        currency="EUR",
        price=price,
        quote_time=quote_time,
        volume=1000,
        ter=0.19,
        provider="Vanguard",
        fetched_at=fetched_at,
    )


def test_save_und_lese_instrument_und_quote(repo: QuoteRepository) -> None:
    repo.save_quote(
        _quote(160.98, "2026-07-12T17:00:00+00:00", "2026-07-12T17:00:00+00:00")
    )

    instrument = repo.get_instrument_by_isin("IE00B3RBWM25")
    assert instrument is not None
    assert instrument["symbol"] == "VGWL.DE"
    assert instrument["ter"] == 0.19

    latest = repo.get_latest_quote(instrument["id"])
    assert latest is not None
    assert latest["price"] == 160.98


def test_upsert_aktualisiert_metadaten_ohne_duplikat(repo: QuoteRepository) -> None:
    repo.save_quote(
        _quote(160.0, "2026-07-12T17:00:00+00:00", "2026-07-12T17:00:00+00:00")
    )
    repo.save_quote(
        _quote(161.0, "2026-07-12T18:00:00+00:00", "2026-07-12T18:00:00+00:00")
    )

    instruments = repo.list_instruments()
    assert len(instruments) == 1  # nur ein Instrument

    history = repo.get_history(instruments[0]["id"])
    assert len(history) == 2  # zwei Kurspunkte
    assert history[0]["price"] == 161.0  # neueste zuerst


def test_dedup_gleicher_quote_time(repo: QuoteRepository) -> None:
    repo.save_quote(
        _quote(160.0, "2026-07-12T17:00:00+00:00", "2026-07-12T17:00:00+00:00")
    )
    repo.save_quote(
        _quote(999.0, "2026-07-12T17:00:00+00:00", "2026-07-12T18:00:00+00:00")
    )

    instrument = repo.get_instrument_by_isin("IE00B3RBWM25")
    history = repo.get_history(instrument["id"])
    assert len(history) == 1  # gleicher quote_time → kein zweiter Punkt


def test_history_limit_und_grenzen(repo: QuoteRepository) -> None:
    for hour in range(10, 15):
        timestamp = f"2026-07-12T{hour:02d}:00:00+00:00"
        repo.save_quote(_quote(100.0 + hour, timestamp, timestamp))

    instrument = repo.get_instrument_by_isin("IE00B3RBWM25")
    limited = repo.get_history(instrument["id"], limit=2)
    assert len(limited) == 2

    ranged = repo.get_history(
        instrument["id"],
        date_from="2026-07-12T12:00:00+00:00",
        date_to="2026-07-12T13:00:00+00:00",
    )
    assert len(ranged) == 2


def test_migration_ergaenzt_die_neuen_spalten(tmp_path) -> None:
    """Bestehende Datenbanken ziehen beim Start nach — ohne Zutun.

    Nachgestellt wird eine DB im alten Stand: beide Tabellen ohne die neuen
    Spalten. `init_db` muss sie ergaenzen, und ein zweiter Lauf darf nicht
    daran scheitern, dass sie schon da sind.
    """
    import sqlite3

    from app.persistence.db import init_db

    db_file = str(tmp_path / "alt.db")
    with sqlite3.connect(db_file) as connection:
        connection.executescript(
            """
            CREATE TABLE instruments (
                id INTEGER PRIMARY KEY, isin TEXT, symbol TEXT NOT NULL,
                exchange TEXT, name TEXT, type TEXT, currency TEXT,
                provider TEXT, ter REAL, replication TEXT, fund_size REAL,
                meta_fetched_at TEXT
            );
            CREATE TABLE instrument_overrides (
                instrument_id INTEGER PRIMARY KEY,
                ter REAL, volatility REAL, accumulating INTEGER,
                updated_at TEXT NOT NULL
            );
            """
        )

    init_db(db_file)
    init_db(db_file)  # zweimal: die Migration muss idempotent sein

    with sqlite3.connect(db_file) as connection:
        connection.row_factory = sqlite3.Row
        instrument_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(instruments)")
        }
        overrides = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(instrument_overrides)")
        }

    # `source` gehört dazu: Der Detailbereich nennt die Quelle, und ohne Nachzug
    # stünde dort auf jeder bestehenden Datenbank dauerhaft nichts.
    assert {"fund_domicile", "fund_currency", "source"} <= instrument_columns
    assert {
        "provider",
        "replication",
        "fund_size",
        "fund_domicile",
        "fund_currency",
    } <= overrides


def test_duplikate_verlieren_weder_overrides_noch_daily_wasserzeichen(tmp_path) -> None:
    """Beim Zusammenführen von Symbol-Duplikaten darf nichts verschwinden.

    Vor dem UNIQUE-Index konnten durch parallele Erst-Requests zwei Zeilen mit
    demselben Symbol entstehen. Umgehängt wurden bisher nur `quotes` und
    `daily_closes` — `daily_meta` und `instrument_overrides` blieben am
    Duplikat hängen und fielen dem `ON DELETE CASCADE` zum Opfer.

    Nachgestellt wird der ungünstige Fall: Die von Hand gepflegten Kennzahlen
    und das Daily-Wasserzeichen liegen **am Duplikat**, nicht am Keeper.
    """
    import sqlite3

    from app.persistence.db import init_db
    from app.persistence.migration_run import run_migration

    db_file = str(tmp_path / "duplikate.db")
    with sqlite3.connect(db_file) as connection:
        connection.executescript(
            """
            CREATE TABLE instruments (
                id INTEGER PRIMARY KEY, isin TEXT, symbol TEXT NOT NULL,
                exchange TEXT, name TEXT, type TEXT, currency TEXT,
                provider TEXT, ter REAL, replication TEXT, fund_size REAL,
                first_seen TEXT NOT NULL, meta_fetched_at TEXT
            );
            CREATE TABLE quotes (
                id INTEGER PRIMARY KEY, instrument_id INTEGER NOT NULL,
                price REAL NOT NULL, currency TEXT, quote_time TEXT,
                fetched_at TEXT NOT NULL
            );
            CREATE TABLE daily_closes (
                instrument_id INTEGER NOT NULL, date TEXT NOT NULL,
                close REAL NOT NULL, currency TEXT,
                PRIMARY KEY (instrument_id, date)
            );
            CREATE TABLE daily_meta (
                instrument_id INTEGER PRIMARY KEY,
                fetched_from TEXT, fetched_to TEXT
            );
            CREATE TABLE instrument_overrides (
                instrument_id INTEGER PRIMARY KEY,
                ter REAL, volatility REAL, accumulating INTEGER,
                updated_at TEXT NOT NULL
            );

            -- 1 gewinnt (hat eine ISIN), 2 ist das Duplikat
            INSERT INTO instruments (id, isin, symbol, first_seen)
                 VALUES (1, 'IE00B4L5Y983', 'EUNL.DE', '2026-01-01');
            INSERT INTO instruments (id, isin, symbol, first_seen)
                 VALUES (2, NULL, 'EUNL.DE', '2026-01-02');

            INSERT INTO quotes (instrument_id, price, fetched_at)
                 VALUES (2, 128.7, '2026-01-02');
            INSERT INTO daily_closes (instrument_id, date, close)
                 VALUES (2, '2026-01-02', 128.7);
            INSERT INTO daily_meta (instrument_id, fetched_from, fetched_to)
                 VALUES (2, '2025-01-01', '2026-01-02');
            INSERT INTO instrument_overrides (instrument_id, ter, updated_at)
                 VALUES (2, 0.2, '2026-01-02');
            """
        )

    # Die Bereinigung läuft seit T-21 Teil 3 im **bestätigten** Umzug, nicht
    # mehr im Start: `init_db` erkennt nur noch, `run_migration` führt aus.
    init_db(db_file)
    run_migration(db_file, rejected_at="2026-08-25T12:00:00+00:00")

    with sqlite3.connect(db_file) as connection:
        connection.row_factory = sqlite3.Row
        instrument_rows = connection.execute("SELECT id FROM instruments").fetchall()
        override = connection.execute(
            "SELECT instrument_id, json_extract(value, '$') AS ter FROM detail_overrides WHERE field='ter'"
        ).fetchall()
        meta = connection.execute(
            "SELECT instrument_id, fetched_from, fetched_to FROM daily_meta"
        ).fetchall()

    assert [row["id"] for row in instrument_rows] == [1], (
        "das Duplikat muss verschwinden"
    )

    assert len(override) == 1, "der von Hand gepflegte Wert darf nicht verlorengehen"
    assert override[0]["instrument_id"] == 1
    assert override[0]["ter"] == 0.2

    assert len(meta) == 1, "das Daily-Wasserzeichen darf nicht verlorengehen"
    assert meta[0]["instrument_id"] == 1
    assert (meta[0]["fetched_from"], meta[0]["fetched_to"]) == (
        "2025-01-01",
        "2026-01-02",
    )


def _legacy_db_with_duplicate(db_file: str, extra_sql: str) -> None:
    """Legt eine DB im Vor-Index-Stand an: zwei Zeilen mit demselben Symbol.

    Args:
        db_file: Dateipfad der anzulegenden SQLite-Datei.
        extra_sql: Weitere INSERTs für den jeweiligen Testfall.
    """
    import sqlite3

    with sqlite3.connect(db_file) as connection:
        connection.executescript(
            """
            CREATE TABLE instruments (
                id INTEGER PRIMARY KEY, isin TEXT, symbol TEXT NOT NULL,
                exchange TEXT, name TEXT, type TEXT, currency TEXT,
                provider TEXT, ter REAL, replication TEXT, fund_size REAL,
                first_seen TEXT NOT NULL, meta_fetched_at TEXT
            );
            CREATE TABLE daily_meta (
                instrument_id INTEGER PRIMARY KEY,
                fetched_from TEXT, fetched_to TEXT
            );
            CREATE TABLE instrument_overrides (
                instrument_id INTEGER PRIMARY KEY,
                ter REAL, volatility REAL, accumulating INTEGER,
                updated_at TEXT NOT NULL
            );

            INSERT INTO instruments (id, isin, symbol, first_seen)
                 VALUES (1, 'IE00B4L5Y983', 'EUNL.DE', '2026-01-01');
            INSERT INTO instruments (id, isin, symbol, first_seen)
                 VALUES (2, NULL, 'EUNL.DE', '2026-01-02');
            """
            + extra_sql
        )


def test_overrides_werden_feldweise_zusammengefuehrt(tmp_path) -> None:
    """Bei einem Konflikt gewinnt der Keeper — aber nur Feld für Feld.

    Zeilenweise zu entscheiden hieße, die Lücken des Gewinners offen zu lassen,
    obwohl das Duplikat sie füllen könnte. Beides sind von Hand gepflegte
    Werte; keiner davon darf verlorengehen, nur weil der andere danebensteht.
    """
    import sqlite3

    from app.persistence.db import init_db
    from app.persistence.migration_run import run_migration

    db_file = str(tmp_path / "konflikt.db")
    _legacy_db_with_duplicate(
        db_file,
        """
        -- Keeper: TER gepflegt, Volatilität offen
        INSERT INTO instrument_overrides (instrument_id, ter, volatility, updated_at)
             VALUES (1, 0.20, NULL, '2026-01-01');
        -- Duplikat: beides gepflegt — die TER kollidiert
        INSERT INTO instrument_overrides (instrument_id, ter, volatility, updated_at)
             VALUES (2, 0.99, 12.5, '2026-02-01');
        """,
    )

    # Die Bereinigung läuft seit T-21 Teil 3 im **bestätigten** Umzug, nicht
    # mehr im Start: `init_db` erkennt nur noch, `run_migration` führt aus.
    init_db(db_file)
    run_migration(db_file, rejected_at="2026-08-25T12:00:00+00:00")

    with sqlite3.connect(db_file) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT DISTINCT instrument_id FROM detail_overrides").fetchall()
    stored = QuoteRepository(db_file).get_overrides(rows[0]['instrument_id'])

    assert len(rows) == 1
    assert stored["ter"] == 0.20, "der Keeper behält bei Konflikt das letzte Wort"
    assert stored["volatility"] == 12.5, "seine Lücke füllt das Duplikat"
    assert stored["updated_at"] == "2026-02-01", "der jüngere Stand zählt"


def test_daily_spannen_mit_luecke_werden_nicht_zusammengezogen(tmp_path) -> None:
    """Eine Lücke zwischen zwei Spannen darf nicht überdeckt werden.

    Das Wasserzeichen sagt „diese Spanne ist geholt". Würden zwei getrennte
    Spannen zu einer verschmolzen, behauptete es Tage als geholt, die niemand
    geholt hat — und der nächste Abgleich überspränge sie dauerhaft.
    """
    import sqlite3

    from app.persistence.db import init_db
    from app.persistence.migration_run import run_migration

    db_file = str(tmp_path / "luecke.db")
    _legacy_db_with_duplicate(
        db_file,
        """
        INSERT INTO daily_meta (instrument_id, fetched_from, fetched_to)
             VALUES (1, '2026-06-01', '2026-08-01');
        -- endet lange vor dem Keeper-Beginn: dazwischen fehlen Monate
        INSERT INTO daily_meta (instrument_id, fetched_from, fetched_to)
             VALUES (2, '2025-01-01', '2025-03-01');
        """,
    )

    # Die Bereinigung läuft seit T-21 Teil 3 im **bestätigten** Umzug, nicht
    # mehr im Start: `init_db` erkennt nur noch, `run_migration` führt aus.
    init_db(db_file)
    run_migration(db_file, rejected_at="2026-08-25T12:00:00+00:00")

    with sqlite3.connect(db_file) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT * FROM daily_meta").fetchall()

    assert len(rows) == 1
    assert rows[0]["instrument_id"] == 1
    assert (rows[0]["fetched_from"], rows[0]["fetched_to"]) == (
        "2026-06-01",
        "2026-08-01",
    )


def test_ueberlappende_daily_spannen_werden_geweitet(tmp_path) -> None:
    """Überlappen sich die Spannen, ist die Vereinigung lückenlos — also zulässig."""
    import sqlite3

    from app.persistence.db import init_db
    from app.persistence.migration_run import run_migration

    db_file = str(tmp_path / "ueberlappung.db")
    _legacy_db_with_duplicate(
        db_file,
        """
        INSERT INTO daily_meta (instrument_id, fetched_from, fetched_to)
             VALUES (1, '2026-01-01', '2026-08-01');
        INSERT INTO daily_meta (instrument_id, fetched_from, fetched_to)
             VALUES (2, '2025-01-01', '2026-03-01');
        """,
    )

    # Die Bereinigung läuft seit T-21 Teil 3 im **bestätigten** Umzug, nicht
    # mehr im Start: `init_db` erkennt nur noch, `run_migration` führt aus.
    init_db(db_file)
    run_migration(db_file, rejected_at="2026-08-25T12:00:00+00:00")

    with sqlite3.connect(db_file) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute("SELECT * FROM daily_meta").fetchone()

    assert (row["fetched_from"], row["fetched_to"]) == ("2025-01-01", "2026-08-01")


def test_gescheiterte_anreicherung_loescht_die_gespeicherten_etf_daten_nicht(
    repo: QuoteRepository,
) -> None:
    """Ein Ausfall bei justETF darf den letzten bekannten Stand nicht wegwischen.

    Das ist am 2026-08-18 real passiert: Ein Refresh über einen Pfad ohne ISIN
    ließ die Anreicherung aus, die Antwort trug deshalb leere ETF-Felder — und
    der Upsert schrieb sie alle nach `NULL`. TER, Replikationsart,
    Fondsvolumen und Thesaurierung waren weg, obwohl niemand sie geändert hat.

    `metadata_complete=False` sagt: „Diese Antwort weiß über die ETF-Extras
    nichts." Sie darf den gespeicherten Stand dann nicht ersetzen.
    """
    complete_response = QuoteResponse(
        symbol="EUNL.DE",
        identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
        exchange="Xetra",
        name="iShares Core MSCI World",
        type="etf",
        currency="EUR",
        price=128.7,
        quote_time="2026-08-18T10:00:00+00:00",
        ter=0.2,
        provider="iShares",
        replication="Physical",
        fund_size=129445.0,
        fund_domicile="Ireland",
        fund_currency="USD",
        volatility=10.68,
        accumulating=True,
        source="yfinance+justetf",
        fetched_at="2026-08-18T10:00:00+00:00",
    )
    repo.save_quote(complete_response)

    # Derselbe Kurs, aber ohne jede ETF-Angabe — so sieht eine Antwort aus,
    # wenn justETF nicht erreichbar war.
    without_enrichment = QuoteResponse(
        symbol="EUNL.DE",
        identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
        exchange="Xetra",
        name="iShares Core MSCI World",
        type="etf",
        currency="EUR",
        price=129.1,
        quote_time="2026-08-18T11:00:00+00:00",
        source="yfinance",
        metadata_complete=False,
        fetched_at="2026-08-18T11:00:00+00:00",
    )
    repo.save_quote(without_enrichment)

    stored = repo.get_instrument_by_isin("IE00B4L5Y983")

    assert stored["ter"] == 0.2
    assert stored["provider"] == "iShares"
    assert stored["replication"] == "Physical"
    assert stored["fund_size"] == 129445.0
    assert stored["fund_domicile"] == "Ireland"
    assert stored["fund_currency"] == "USD"
    assert stored["volatility"] == 10.68
    assert stored["accumulating"] == 1
    # Die Herkunft gehört zum selben Stand: Sie beschreibt die Werte, die
    # stehengeblieben sind — nicht den Abruf, der nichts geliefert hat.
    assert stored["source"] == "yfinance+justetf"


def test_erfolgreiche_anreicherung_darf_felder_weiterhin_leeren(
    repo: QuoteRepository,
) -> None:
    """Die Gegenrichtung — sonst wäre aus dem Schutz ein Einbahnstraßen-Cache.

    Liefert justETF erfolgreich und lässt ein Feld dabei bewusst leer, muss der
    gespeicherte Wert verschwinden. „Erfolgreich abgefragt, Feld leer" ist eine
    Aussage; „nicht abgefragt" ist keine.
    """
    repo.save_quote(
        QuoteResponse(
            identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
            symbol="EUNL.DE",
            name="EUNL.DE Testpapier",
            currency="EUR",
            type="etf",
            price=128.7,
            quote_time="2026-08-18T10:00:00+00:00",
            ter=0.2,
            provider="iShares",
            fetched_at="2026-08-18T10:00:00+00:00",
        )
    )
    repo.save_quote(
        QuoteResponse(
            identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
            symbol="EUNL.DE",
            name="EUNL.DE Testpapier",
            currency="EUR",
            type="etf",
            price=129.1,
            quote_time="2026-08-18T11:00:00+00:00",
            ter=None,
            provider="iShares",
            fetched_at="2026-08-18T11:00:00+00:00",
        )
    )

    assert repo.get_instrument_by_isin("IE00B4L5Y983")["ter"] is None


def test_erster_insert_mit_unvollstaendigen_metadaten(repo: QuoteRepository) -> None:
    """Ein neues Papier ohne belastbare ETF-Felder muss sich anlegen lassen.

    `_writable_fields` liefert bei `metadata_complete=False` nur die Nicht-ETF-
    Spalten. Baute der INSERT seine Spaltenliste weiter aus `_META_FIELDS`,
    zählte er dreizehn Platzhalter gegen vier Werte und brach mit
    `Incorrect number of bindings supplied` ab — ein 500 auf einem schlichten
    GET. Ausgelöst von jedem Papier, dessen justETF-Abruf beim ersten Kontakt
    scheitert.

    **Das Beispiel hat gewechselt.** Hier stand `BTC-USD`, weil eine
    Kryptowährung nie belastbare ETF-Felder mitbringt. Seit T-21 Teil 3 lässt
    sich ein Symbol ohne Handelsplatz nicht mehr anlegen; ob das so bleiben
    soll, klärt `T-31-papiere-ohne-mic.md`. Der geprüfte Fehler hing nie an
    der Gattung, sondern an der Platzhalterzahl — `GOLD.SG` mit leeren
    Metadaten löst ihn genauso aus.
    """
    repo.save_quote(
        QuoteResponse(
            identity=ListedIdentityOut(ticker="GOLD", mic="XSTU", isin=None),
            symbol="GOLD.SG",
            name="GOLD.SG Testpapier",
            # **Die Gattung war hier nur beiläufig leer.** Geprüft wird die
            # Platzhalterzahl des INSERT bei `metadata_complete=False`, nicht
            # das Fehlen des Typs; seit T-38 ist er Pflicht, und ein Stuttgarter
            # Gold-Tracker ist ohnehin ein `etc`.
            type="etc",
            currency="EUR",
            price=122.41,
            quote_time="2026-08-19T10:00:00+00:00",
            fetched_at="2026-08-19T10:00:00+00:00",
            metadata_complete=False,
        )
    )

    instrument = repo.get_instrument_by_symbol("GOLD.SG")
    assert instrument is not None
    assert instrument["currency"] == "EUR"
    # Die geschützten Felder bleiben leer statt mit Platzhaltern gefüllt.
    assert instrument["ter"] is None
    assert instrument["provider"] is None


def test_ein_papier_ohne_handelsplatz_wird_nicht_angelegt(
    repo: QuoteRepository,
) -> None:
    """Der Zustand nach T-21 Teil 3 — **festgehalten, nicht gutgeheißen**.

    Eine Kryptowährung hat keinen MIC nach ISO 10383; unter der Pflichtregel
    lässt sie sich deshalb nicht speichern. Ob StockInfo diese Gattung weiter
    bedienen soll, ist **offen** und liegt als `T-31-papiere-ohne-mic.md` auf
    dem Board. Dieser Test hält fest, was heute geschieht, damit die spätere
    Entscheidung eine sichtbare Stelle zum Ändern hat — er ist keine Zusage,
    dass es so bleibt.

    Abgelehnt wird mit einem eigenen Fehler statt mit einer
    `NOT NULL`-Verletzung: dieselbe Ablehnung, aber sie sagt, was fehlt.
    """
    # Seit Runde 40 mit einem **vorhandenen, aber ungültigen** Wert: `ticker`
    # und `mic` sind nicht-nullbare Pflichtfelder, „gar keine Identität" lässt
    # sich am Modell nicht mehr ausdrücken. Für eine Kryptowährung gibt es
    # keinen ISO-10383-MIC — das Länderpräfix ist der nächstbeste Griff, und
    # genau den lehnt `canonical_identity` ab.
    with pytest.raises(IncompleteIdentityError) as rejected:
        repo.save_quote(
            QuoteResponse(
                identity=ListedIdentityOut(ticker="BTC", mic="US", isin=None),
                symbol="BTC-USD",
                name="BTC-USD Testpapier",
                # Ebenfalls beiläufig: Abgelehnt wird, weil `US` die
                # MIC-Schreibweise nicht erfüllt, nicht wegen der Gattung.
                type="crypto",
                currency="USD",
                price=61234.0,
                quote_time="2026-08-19T10:00:00+00:00",
                fetched_at="2026-08-19T10:00:00+00:00",
                metadata_complete=False,
            )
        )

    assert rejected.value.symbol == "BTC-USD"
    assert repo.get_instrument_by_symbol("BTC-USD") is None


def test_unvollstaendige_antwort_setzt_den_metadaten_zeitstempel_nicht_hoch(
    repo: QuoteRepository,
) -> None:
    """Sonst läuft `metadata_ttl_days` leer und justETF wird nie wieder gefragt.

    `_etf_metadata_is_stale` liest genau diese Spalte. Wandert sie bei jeder
    unvollständigen Antwort mit, gilt der Stand dauerhaft als frisch — und der
    Scheduler läuft weit häufiger als die sieben Tage. Ein ETF, der seine
    Kennzahlen beim ersten Kontakt nicht bekam, behielte sie für immer leer.
    """
    repo.save_quote(
        QuoteResponse(
            identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
            symbol="EUNL.DE",
            name="EUNL.DE Testpapier",
            currency="EUR",
            type="etf",
            price=128.7,
            quote_time="2026-08-01T10:00:00+00:00",
            ter=0.2,
            provider="iShares",
            fetched_at="2026-08-01T10:00:00+00:00",
        )
    )
    repo.save_quote(
        QuoteResponse(
            identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
            symbol="EUNL.DE",
            name="EUNL.DE Testpapier",
            currency="EUR",
            type="etf",
            price=129.1,
            quote_time="2026-08-19T11:00:00+00:00",
            fetched_at="2026-08-19T11:00:00+00:00",
            metadata_complete=False,
        )
    )

    instrument = repo.get_instrument_by_isin("IE00B4L5Y983")
    assert instrument["meta_fetched_at"] == "2026-08-01T10:00:00+00:00"
    assert instrument["ter"] == 0.2  # der gepflegte Stand bleibt ohnehin stehen


def test_erster_insert_ohne_metadaten_gilt_sofort_als_faellig(
    repo: QuoteRepository,
) -> None:
    """Kein Zeitstempel heißt „nie geholt" — der nächste Abruf sieht nach."""
    repo.save_quote(
        QuoteResponse(
            identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
            symbol="EUNL.DE",
            name="EUNL.DE Testpapier",
            currency="EUR",
            type="etf",
            price=128.7,
            quote_time="2026-08-19T10:00:00+00:00",
            fetched_at="2026-08-19T10:00:00+00:00",
            metadata_complete=False,
        )
    )

    assert repo.get_instrument_by_isin("IE00B4L5Y983")["meta_fetched_at"] is None


def test_ein_verlorenes_rennen_meldet_keine_neuanlage(
    repo: QuoteRepository, monkeypatch
) -> None:
    """`#2j2`: der Konfliktzweig, deterministisch — **das ist der Beleg**.

    Der Thread-Test darunter ist die realistische Probe, aber kein Beweis: Ob
    zwei Schreiber wirklich kollidieren, entscheidet das Timing, und eine
    Mutationsprobe hat gezeigt, dass der `IntegrityError`-Zweig dort nur in
    zwei von drei Läufen überhaupt erreicht wird.

    Hier wird das Rennen deshalb erzwungen: Der Preflight sieht die schon
    vorhandene Zeile **einmal** nicht — genau die Lage, in der ein
    konkurrierender Insert ihn überholt hat. Der `INSERT` läuft in den
    UNIQUE-Index, und die Antwort muss `created=False` lauten, nicht `201`.
    """
    stored = _quote(128.4, "2026-08-19T10:00:00+00:00", "2026-08-19T10:00:00+00:00")
    repo.save_quote(stored)

    real_find = QuoteRepository._find_instrument_id
    lookups: list[int] = []

    def blind_on_first_call(connection, symbol, identity):
        lookups.append(1)
        if len(lookups) == 1:
            return None
        return real_find(connection, symbol, identity)

    monkeypatch.setattr(
        QuoteRepository, "_find_instrument_id", staticmethod(blind_on_first_call)
    )

    saved = repo.save_quote(
        _quote(129.9, "2026-08-19T11:00:00+00:00", "2026-08-19T11:00:00+00:00")
    )

    assert len(lookups) == 2, "der zweite Blick gehört in den Konfliktzweig"
    assert saved.created is False, "ein verlorenes Rennen ist keine Neuanlage"
    assert repo.get_instrument_by_isin("IE00B3RBWM25")["symbol"] == "VGWL.DE"


def _blind_first_lookup(monkeypatch) -> list[tuple]:
    """Macht den Preflight **einmal** blind und protokolliert die Suchen.

    Die Lage, die im Betrieb ein konkurrierender Insert erzeugt: Der erste
    Blick sieht die vorhandene Zeile nicht, der `INSERT` läuft in den
    Eindeutigkeitsindex, und der Retry muss sie wiederfinden.

    Returns:
        Die Liste der Identitäten, mit denen gesucht wurde — daran hängt die
        eigentliche Aussage des Tests darunter.
    """
    real_find = QuoteRepository._find_instrument_id
    lookups: list[tuple] = []

    def recording(connection, symbol, identity):
        lookups.append((identity.ticker, identity.mic))
        if len(lookups) == 1:
            return None
        return real_find(connection, symbol, identity)

    monkeypatch.setattr(QuoteRepository, "_find_instrument_id", staticmethod(recording))
    return lookups


def test_der_retry_sucht_mit_derselben_identitaet_wie_der_preflight(
    repo: QuoteRepository, monkeypatch
) -> None:
    """**Befund 2 aus Runde 40** — am aliaslosen Listing ohne ISIN.

    Der Retry nach `IntegrityError` fragte nur nach ISIN und Symbol. Bei
    `AAPL/XNAS` gibt es keine ISIN, und `AAPL` bezeichnet kein Listing — also
    fand er nichts, reichte den `IntegrityError` durch, und aus dem für `#2j2`
    zugesagten `created=false` wurde ein `500`.

    Der bestehende Rennen-Test blieb grün, weil sein Papier `VGWL.DE` eine ISIN
    trägt: Dort findet auch die alte Suche die Zeile wieder. Erst ein Papier
    **ohne** ISIN und **ohne** Suffix trennt die beiden Fassungen.

    Geprüft wird deshalb beides: das Ergebnis **und** womit gesucht wurde.
    """
    us_paper = _quote(
        189.5, "2026-08-19T10:00:00+00:00", "2026-08-19T10:00:00+00:00"
    ).model_copy(
        update={
            "symbol": "AAPL",
            "identity": ListedIdentityOut(ticker="AAPL", mic="XNAS"),
        }
    )
    repo.save_quote(us_paper)

    lookups = _blind_first_lookup(monkeypatch)
    saved = repo.save_quote(us_paper.model_copy(update={"price": 191.0}))

    assert saved.created is False, "ein verlorenes Rennen ist keine Neuanlage"
    assert lookups == [("AAPL", "XNAS"), ("AAPL", "XNAS")], (
        "der Retry muss dieselbe Identität kennen wie der Preflight"
    )


def test_zwei_zeilen_um_dieselbe_identitaet_melden_einen_konflikt(
    repo: QuoteRepository,
) -> None:
    """**Befund 2 aus Runde 40**, zweiter Teil — ein gewachsener Bestand.

    `AAPL/XNAS` liegt ohne ISIN im Bestand, `AAPL/XNYS` mit ISIN. Wandert
    dieselbe ISIN nach XNAS, findet die ISIN-Suche die XNYS-Zeile, und deren
    Aktualisierung kollidiert mit der XNAS-Zeile.

    Das ist kein Programmfehler und kein Rennen: Beide Zeilen beschreiben nach
    `one_active_listing_per_isin` dasselbe Listing. Sie **zusammenzuführen** ist
    eine Datenoperation mit eigener Entscheidung — welche `listing_id`
    überlebt, wohin die Kurspunkte wandern — und gehört nicht in einen
    Kursabruf. Bis dahin muss der Fall sagen, was er ist, statt als
    `IntegrityError` ein `500` zu werden.
    """
    base = _quote(189.5, "2026-08-19T10:00:00+00:00", "2026-08-19T10:00:00+00:00")
    repo.save_quote(
        base.model_copy(
            update={
                "symbol": "AAPL",
                "identity": ListedIdentityOut(ticker="AAPL", mic="XNAS"),
            }
        )
    )
    repo.save_quote(
        base.model_copy(
            update={
                "symbol": "AAPL",
                "identity": ListedIdentityOut(
                    ticker="AAPL", mic="XNYS", isin="US0378331005"
                ),
            }
        )
    )

    with pytest.raises(IdentityConflictError) as conflict:
        repo.save_quote(
            base.model_copy(
                update={
                    "symbol": "AAPL",
                    "identity": ListedIdentityOut(
                        ticker="AAPL", mic="XNAS", isin="US0378331005"
                    ),
                }
            )
        )

    assert conflict.value.identity == ListedIdentityOut(
        ticker="AAPL", mic="XNAS", isin="US0378331005"
    )
    assert conflict.value.isin == "US0378331005"


def test_der_verlorene_anlegeversuch_kostet_die_transaktion_nicht(
    repo: QuoteRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Das UNIQUE-Rennen beim Anlegen, nachgestellt in einem Prozess.

    Seit T-91 warten Schreiber mit `BEGIN IMMEDIATE` aufeinander; in einem
    Prozess tritt das Rennen deshalb nicht mehr von selbst auf. Nachgestellt
    wird es so: Die erste Suche sieht die vorhandene Zeile nicht, das Anlegen
    stößt an den Index. Danach muss der Retry die Zeile finden **und** dieselbe
    Transaktion den Kurspunkt noch schreiben — das trägt der SAVEPOINT.
    """
    first = repo.save_quote(_quote(128.0, "2026-08-19T09:00:00+00:00", "2026-08-19T09:00:00+00:00"))
    find = QuoteRepository._find_instrument_id
    calls = []

    def blind_once(session, symbol, identity):  # noqa: ANN001, ANN202
        calls.append(symbol)
        return None if len(calls) == 1 else find(session, symbol, identity)

    monkeypatch.setattr(QuoteRepository, "_find_instrument_id", staticmethod(blind_once))

    saved = repo.save_quote(_quote(129.5, "2026-08-19T10:00:00+00:00", "2026-08-19T10:00:00+00:00"))

    assert len(calls) == 2, "das Anlegen ist nicht am Index gescheitert — falscher Aufbau"
    assert saved == SavedQuote(first.instrument_id, created=False)
    assert [point["price"] for point in repo.get_history(first.instrument_id)] == [129.5, 128.0]


def test_genau_ein_paralleler_erstschreiber_legt_an(repo: QuoteRepository) -> None:
    """`#2j2`: `created` kommt aus der schreibenden Transaktion.

    Acht gleichzeitige Erstanlagen desselben Papiers — nur **eine** darf
    `created=True` melden. Ein Existenzcheck *vor* dem Schreiben bestünde
    diesen Test nicht: Alle acht sähen eine leere Tabelle, alle acht meldeten
    Neuanlage, und der Aufnahmeweg antwortete siebenmal `201` für ein Papier,
    das ein anderer gerade angelegt hat.

    Geprüft wird deshalb mit echten Threads und einer Barriere, nicht
    nacheinander — wie schon die Verriegelung des Migrations-Gates.
    """
    parallel = 8
    at_the_line = threading.Barrier(parallel)
    results: list[SavedQuote] = []
    results_lock = threading.Lock()

    def save_it() -> None:
        at_the_line.wait(timeout=10)
        saved = repo.save_quote(
            _quote(128.4, "2026-08-19T10:00:00+00:00", "2026-08-19T10:00:00+00:00")
        )
        with results_lock:
            results.append(saved)

    threads = [threading.Thread(target=save_it) for _ in range(parallel)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)

    assert not any(thread.is_alive() for thread in threads), "ein Thread hängt"
    # **Die Gesamtzahl zuerst.** Eine Ausnahme in einem Thread lässt pytest
    # kalt — der Thread hängt dann schlicht nichts an `results`, und eine
    # Prüfung, die nur `count(True) == 1` fordert, bliebe grün, obwohl die
    # Hälfte der Schreiber abgestürzt ist. Genau das hat die Mutationsprobe
    # an diesem Test gezeigt.
    assert len(results) == parallel, f"{len(results)} von {parallel} Schreibern zurück"
    assert [saved.created for saved in results].count(True) == 1, (
        "genau einer legt an, die übrigen finden die Zeile vor"
    )
    assert len({saved.instrument_id for saved in results}) == 1, (
        "alle acht meinen dasselbe Instrument"
    )


def test_ein_refresh_loescht_den_namen_nicht(repo: QuoteRepository) -> None:
    """**Der Befund aus dem UI-Lauf T-35 — sichtbar nach genau einem Klick.**

    Der Geschwistertest darüber schützt die ETF-Extras. Diesen Fall deckte er
    nicht ab, und der Unterschied ist der Anlass, nicht die Absicht: Dort
    entscheidet die **Herkunft** der Antwort (`metadata_complete`), hier ihr
    **Wert**.

    Name und Gattung beschreiben das *Papier*, nicht den *Kurs*. Der
    Plugin-Vertrag trennt das richtig: `Resolved` trägt beide, `Quote` trägt
    Preis, Währung, Zeitpunkt und Volumen. Ein Kurs ist ein Preis zu einer
    Zeit und weiß nichts über die Gattung seines Papiers.

    Nur schrieb der Kurs-Weg diese Spalten trotzdem mit — aus der Zeit vor
    T-23, als der Anbieter beides mitlieferte. Nach `POST /refresh/{isin}`
    stand der Name auf ``NULL``, bei **jedem** Papier, ohne Fehlermeldung.

    Geprüft werden beide Richtungen; nur zusammen sind sie die Regel.
    """

    def response_for(
        name: str, instrument_type: str, price: float, hour_of_day: int
    ) -> QuoteResponse:
        return QuoteResponse(
            symbol="EUNL.DE",
            identity=ListedIdentityOut(ticker="EUNL", mic="XETR", isin="IE00B4L5Y983"),
            exchange="Xetra",
            name=name,
            type=instrument_type,
            currency="EUR",
            price=price,
            quote_time=f"2026-08-28T{hour_of_day:02d}:00:00+00:00",
            fetched_at=f"2026-08-28T{hour_of_day:02d}:00:00+00:00",
        )

    repo.save_quote(response_for("ISHARES CORE MSCI WORLD", "etf", 128.2, 10))

    # Ein Kurs-Refresh: Er kennt weder Namen noch Gattung, weil der Vertrag
    # sie im Kurs gar nicht vorsieht.
    #
    # **Der leere String statt `None`, und das ist seit T-38 die schärfere
    # Fassung.** `name` ist im Modell nicht mehr nullbar — der alte Fall lässt
    # sich gar nicht mehr bauen. Das ist aber kein Grund, diese Zusicherung zu
    # streichen: `""` bleibt konstruierbar und ist genau die Lücke, die ein
    # Pflichtfeld **nicht** schließt. Ein Wert, der nichts enthält, sieht dem
    # Repository gegenüber aus wie eine Auskunft und ist keine.
    repo.save_quote(response_for("", "", 129.0, 11))

    stored = repo.get_instrument_by_isin("IE00B4L5Y983")
    assert stored is not None
    assert stored["name"] == "ISHARES CORE MSCI WORLD", (
        "der Refresh hat den Namen gelöscht"
    )
    assert stored["type"] == "etf", "und die Gattung gleich mit"
    quote_row = repo.get_latest_quote(stored["id"])
    assert quote_row is not None and quote_row["price"] == 129.0, (
        "der Kurs selbst muss sehr wohl neu sein — geschützt ist die Beschreibung"
    )

    # Die Gegenrichtung: Eine echte neue Auskunft gewinnt weiterhin — sonst
    # wäre aus dem Schutz ein Einfrieren geworden.
    repo.save_quote(response_for("ISHARES CORE MSCI WORLD UCITS ETF", "etf", 129.5, 12))
    updated = repo.get_instrument_by_isin("IE00B4L5Y983")
    assert updated is not None
    assert updated["name"] == "ISHARES CORE MSCI WORLD UCITS ETF"


def test_die_waehrungspaare_kommen_vollstaendig_und_sortiert(repo: QuoteRepository) -> None:
    """T-97 fragt jeden gespeicherten Kurs ab; dafür braucht es alle Paare."""
    stamp = "2026-10-02T12:00:00+00:00"
    repo.save_fx_rate("USD", "EUR", 0.92, stamp, stamp)
    repo.save_fx_rate("CAD", "EUR", 0.64, stamp, stamp)
    repo.save_fx_rate("CAD", "CHF", 0.58, stamp, stamp)

    assert repo.list_fx_pairs() == [("CAD", "CHF"), ("CAD", "EUR"), ("USD", "EUR")]


def test_ohne_wechselkurse_gibt_es_keine_paare(repo: QuoteRepository) -> None:
    assert repo.list_fx_pairs() == []
