"""Die Vorschau des Identitäts-Umzugs — was sie sagt, und dass sie nichts tut.

Phase 1 aus T-21 Teil 3, Übergabe 2A. `init_db()` läuft im FastAPI-Lifespan,
also bevor die App den ersten Request bedient; ein UI, das erst danach
erreichbar wird, kann niemanden mehr warnen. Deshalb muss die Vorschau ohne
jede Schreiboperation auskommen — und genau das prüft `#2b5` hier, nicht durch
Zusicherung, sondern an einer schreibgeschützten Verbindung.
"""

import sqlite3

import pytest

from app.models import IDENTITY_COLUMNS, IDENTITY_KEYS
from app.persistence.db import init_db
from app.persistence.migration import (
    REASON_NO_SUFFIX,
    REASON_NON_CANONICAL_TICKER,
    REASON_UNKNOWN_SUFFIX,
    identity_of,
    keeps_its_identity,
    plan_migration,
    rejection_reason,
)
from tests.legacy_schema import add_prices, create_legacy_tables


def _legacy_database(path: str, rows: list[tuple[str, str | None]]) -> None:
    """Legt eine Datenbank im Stand **vor** T-21 an — ohne Identitätsspalten.

    Bewusst das alte Schema und nicht `init_db()`: Der interessante Fall ist
    der Bestand, der den Umzug noch vor sich hat. Eine Datenbank, die schon
    durch `init_db()` gelaufen ist, hat die Spalten bereits.

    Args:
        path: Dateipfad der SQLite-Datenbank.
        rows: Paare aus Symbol und ISIN (``None`` erlaubt).
    """
    with sqlite3.connect(path) as connection:
        create_legacy_tables(connection)
        connection.executemany(
            "INSERT INTO instruments (symbol, isin, first_seen) VALUES (?, ?, ?)",
            [(symbol, isin, "2026-01-01T00:00:00+00:00") for symbol, isin in rows],
        )


def _connect(path: str, read_only: bool = False) -> sqlite3.Connection:
    """Öffnet die Testdatenbank, auf Wunsch **schreibgeschützt**."""
    uri = f"file:{path}?mode=ro" if read_only else path
    connection = sqlite3.connect(uri, uri=read_only)
    connection.row_factory = sqlite3.Row
    return connection


@pytest.mark.parametrize(
    ("symbol", "expected"),
    [
        ("VTI", REASON_NO_SUFFIX),
        ("AAPL", REASON_NO_SUFFIX),
        ("", REASON_NO_SUFFIX),
        ("FOO.ZZ", REASON_UNKNOWN_SUFFIX),
        ("EUNL.XETR", REASON_UNKNOWN_SUFFIX),
        ("BRK-B.DE", REASON_NON_CANONICAL_TICKER),
        ("RDS-A.L", REASON_NON_CANONICAL_TICKER),
    ],
    ids=[
        "suffixlos",
        "suffixlos_us",
        "leer",
        "unbekanntes_suffix",
        "mic_als_suffix",
        "bindestrich_ticker",
        "yahoo_schreibweise",
    ],
)
def test_jede_ablehnung_nennt_ihren_grund(symbol: str, expected: str) -> None:
    """Drei Gründe, drei ausgeschriebene Erwartungen.

    `EUNL.XETR` ist der lehrreiche Fall: Der MIC als Suffix ist **kein**
    gültiges Altsymbol — die zweite Eingabeform kommt erst mit dem
    Aufnahmeweg, und im Bestand hat sie nie gestanden. Für die Migration ist
    `XETR` deshalb ein unbekanntes Suffix, nicht der Handelsplatz.
    """
    assert rejection_reason(symbol) == expected


@pytest.mark.parametrize(
    ("symbol", "expected"),
    [
        ("EUNL.DE", ("EUNL", "XETR")),
        ("GOLD.SG", ("GOLD", "XSTU")),
        ("VGWL.DE", ("VGWL", "XETR")),
    ],
    ids=["xetra", "stuttgart", "xetra_zweites"],
)
def test_was_migriert_bekommt_keinen_ablehnungsgrund(
    symbol: str, expected: tuple[str, str]
) -> None:
    """Grund und Identität sind **Gegenstücke** — genau eines von beiden.

    Ein Grund für `EUNL.DE` wäre ein Zustand, den es nicht gibt: eine Zeile,
    die migriert und zugleich abgelehnt ist. Der Typ soll ihn nicht ausdrücken
    können, also liefert `rejection_reason` hier `None`.
    """
    assert identity_of(symbol) == expected
    assert rejection_reason(symbol) is None


def test_die_vorschau_trennt_migration_von_ablehnung(tmp_path) -> None:
    """Der Kern: Wer bleibt, wer geht — und was das kostet.

    Die Erwartungen stehen ausgeschrieben da. Sie mit `identity_of`
    nachzurechnen hieße, die Vorschau mit sich selbst zu bestätigen.
    """
    path = str(tmp_path / "alt.db")
    _legacy_database(
        path,
        [
            ("EUNL.DE", "IE00B4L5Y983"),
            ("GOLD.SG", "DE000A0S9GB0"),
            ("VTI", "US9229087690"),
            ("BRK-B.DE", None),
        ],
    )
    add_prices(path, "GOLD.SG", quotes=3, daily=257)
    add_prices(path, "VTI", quotes=1, daily=0)
    add_prices(path, "BRK-B.DE", quotes=4, daily=9)

    with _connect(path) as connection:
        plan = plan_migration(connection)

    assert plan.needs_migration
    assert [
        (migration.symbol, migration.ticker, migration.mic)
        for migration in plan.migrated
    ] == [
        ("EUNL.DE", "EUNL", "XETR"),
        ("GOLD.SG", "GOLD", "XSTU"),
    ]
    assert [
        (
            rejection.symbol,
            rejection.reason,
            rejection.quotes,
            rejection.daily_closes,
        )
        for rejection in plan.rejected
    ] == [
        ("BRK-B.DE", REASON_NON_CANONICAL_TICKER, 4, 9),
        ("VTI", REASON_NO_SUFFIX, 1, 0),
    ]
    assert (plan.lost_quotes, plan.lost_daily_closes) == (5, 9)


def test_stuttgart_rettet_die_tagesschlusskurse(tmp_path) -> None:
    """Die Reihenfolgewarnung des Entwurfs, als Test statt als Fußnote.

    Ohne `XSTU` im Katalog wäre `GOLD.SG` nicht auflösbar und stünde hier in
    der Ablehnungsliste — mit **257** Tagesschlusskursen daneben. Übergabe 1
    hat den Eintrag gebracht; dieser Test hält fest, was daran hängt.
    """
    path = str(tmp_path / "gold.db")
    _legacy_database(path, [("GOLD.SG", "DE000A0S9GB0")])
    add_prices(path, "GOLD.SG", quotes=0, daily=257)

    with _connect(path) as connection:
        plan = plan_migration(connection)

    assert plan.rejected == ()
    assert (plan.lost_daily_closes, plan.lost_quotes) == (0, 0)
    assert [(migration.ticker, migration.mic) for migration in plan.migrated] == [
        ("GOLD", "XSTU")
    ]


def test_die_vorschau_schreibt_nicht(tmp_path) -> None:
    """`#2b5`: Phase 1 ändert nichts — geprüft, nicht zugesagt.

    Die Verbindung wird **schreibgeschützt** geöffnet. Legte die Vorschau auch
    nur die fehlenden Identitätsspalten an, schlüge SQLite hier fehl. Ein Test,
    der bloß die Zeilen hinterher vergleicht, hätte die Schemaänderung
    übersehen.
    """
    path = str(tmp_path / "ro.db")
    _legacy_database(path, [("EUNL.DE", "IE00B4L5Y983"), ("VTI", None)])

    with _connect(path, read_only=True) as connection:
        plan = plan_migration(connection)

    assert plan.needs_migration
    with _connect(path) as connection:
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(instruments)")
        }
    assert "ticker" not in columns
    assert "mic" not in columns


def test_ein_leeres_alt_schema_ist_arbeit_ohne_rueckfrage(tmp_path) -> None:
    """**Hier stand die falsche Zusage** — und sie war betriebsgefährdend.

    Der Test hieß „ein leerer Bestand steht nicht aus" und behauptete
    `is_pending is False`. Das stimmte für die Zeilen und war für das
    **Schema** falsch: Einer leeren Pre-T-21-Datenbank fehlen `ticker`, `mic`
    und `listing_id` ganz. Der Dienst wäre normal gestartet, und die erste
    Neuanlage wäre an den fehlenden Spalten gebrochen (Codex, Runde 30).

    Richtig ist die Unterscheidung: Es **ist** etwas zu tun, aber es geht
    nichts verloren — also läuft es beim Start durch, ohne Rückfrage. Die
    Zustimmung schützt vor Datenverlust, nicht vor Schemaarbeit.
    """
    path = str(tmp_path / "leer.db")
    _legacy_database(path, [])

    with _connect(path) as connection:
        plan = plan_migration(connection)

    assert plan.needs_migration is True, "die Identitätsspalten fehlen"
    assert plan.needs_confirmation is False, "es geht nichts verloren"
    assert plan.schema_outdated is True
    assert (plan.migrated, plan.rejected, plan.unchanged) == ((), (), 0)


def test_ein_vollstaendig_zugeordneter_altbestand_braucht_die_haertung(
    tmp_path,
) -> None:
    """Der zweite Fall aus Runde 30: Teil 1 ist durch, die Härtung nicht.

    Jede Zeile trägt `ticker` und `mic`, es ist also nichts zu migrieren und
    nichts abzulehnen. Trotzdem sind die Spalten **nullable**, und
    `identity_status` steht noch — die zugesagte Invariante wäre schlicht
    falsch gewesen, und der alte `is_pending` hätte `False` gesagt.
    """
    path = str(tmp_path / "teil1.db")
    _legacy_database(path, [("EUNL.DE", "IE00B4L5Y983")])
    with sqlite3.connect(path) as connection:
        for column in ("ticker", "mic", "listing_id", "identity_status"):
            connection.execute(f"ALTER TABLE instruments ADD COLUMN {column} TEXT")
        connection.execute(
            "UPDATE instruments SET ticker = 'EUNL', mic = 'XETR', "
            "listing_id = 'alt-1', identity_status = 'resolved'"
        )

    with _connect(path) as connection:
        plan = plan_migration(connection)

    assert plan.unchanged == 1, "die Zeile ist bereits zugeordnet"
    assert (plan.migrated, plan.rejected) == ((), ())
    assert plan.schema_outdated is True, "nullable Spalten und identity_status"
    assert plan.needs_migration is True
    assert plan.needs_confirmation is False


def test_ein_fertiger_bestand_hat_nichts_mehr_zu_tun(tmp_path) -> None:
    """Die Gegenprobe — sonst wäre `schema_outdated` immer wahr.

    Nach `init_db` auf einer frischen Datei steht die Zielform: nullable
    `ticker`/`mic`, getaggte Identität mit `CHECK`, `identity_status` weg.
    """
    path = str(tmp_path / "fertig.db")
    assert init_db(path) is False

    with _connect(path) as connection:
        plan = plan_migration(connection)
        columns = {
            row["name"]: row
            for row in connection.execute("PRAGMA table_info(instruments)")
        }

    assert plan.needs_migration is False
    assert plan.schema_outdated is False
    assert "identity_status" not in columns
    # **Bis T-31 stand hier `NOT NULL` auf `ticker`/`mic`** — die richtige
    # Invariante, solange es nur Listings gab. Genau diese Zeile hat den P0 aus
    # Runde 4 gedeckt: Der Frischstart härtete zurück und warf den `CHECK` weg,
    # und der Test nannte das die Zielform.
    assert not any(columns[name]["notnull"] for name in ("ticker", "mic")), (
        "ticker/mic sind seit T-31 nullable — der CHECK bindet sie je Form"
    )
    assert {"kind", "base", "quote_currency"} <= set(columns)
    with _connect(path) as connection:
        ddl = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'instruments'"
        ).fetchone()["sql"]
    assert "kind = 'listed'" in ddl, "die Formregel steht im Schema"


def test_ein_verlustloser_altbestand_wird_beim_start_gehaertet(tmp_path) -> None:
    """Die Kehrseite: `init_db` erledigt es wirklich, statt es nur zu melden.

    Das ist der Fall, in dem der Dienst ohne Rückfrage weiterläuft — dann muss
    das Schema hinterher aber auch **stehen**. Sonst hätte die Unterscheidung
    nur den Namen der Lüge geändert.
    """
    path = str(tmp_path / "verlustlos.db")
    _legacy_database(path, [("EUNL.DE", "IE00B4L5Y983"), ("GOLD.SG", None)])

    assert init_db(path) is False, "nichts geht verloren, also keine Rückfrage"

    with _connect(path) as connection:
        plan = plan_migration(connection)
        rows = {
            row["symbol"]: (row["ticker"], row["mic"])
            for row in connection.execute(
                "SELECT symbol, ticker, mic FROM instruments"
            )
        }

    assert plan.needs_migration is False
    assert rows == {"EUNL.DE": ("EUNL", "XETR"), "GOLD.SG": ("GOLD", "XSTU")}


@pytest.mark.parametrize(
    ("ticker", "mic", "expected"),
    [
        ("AAPL", "XNAS", True),
        ("VTI", "US", False),
        (None, "XETR", False),
        ("EUNL", None, False),
        ("", "XETR", False),
    ],
    ids=["vollstaendig", "laenderpraefix_als_mic", "ohne_ticker", "ohne_mic", "leerer_ticker"],
)
def test_nur_eine_vollstaendige_zuordnung_bleibt_unangetastet(
    ticker: str | None, mic: str | None, expected: bool
) -> None:
    """Das Länderpräfix `US` im MIC-Feld ist keine Identität, sondern ihr Gegenteil.

    Eine solche Zeile wird neu bewertet statt durchgewunken — sonst überlebte
    genau der Wert den Umzug, den T-21 austreibt.
    """
    # Ohne `kind`: So sieht eine Zeile aus der Zeit vor T-31 aus.
    assert keeps_its_identity({"ticker": ticker, "mic": mic}) is expected


# Je Form eine vollständige Belegung. Die Form selbst kommt aus `IDENTITY_KEYS`:
# Fehlt hier eine, schlagen die Tests unten mit `KeyError` fehl.
_COMPLETE_VALUES = {
    "listed": {"ticker": "AAPL", "mic": "XNAS"},
    "pair": {"base": "BTC", "quote_currency": "EUR"},
    "isin_only": {"isin": "DE0001102531"},
    "index": {"index_symbol": "990100-USD-STRD"},
}


@pytest.mark.parametrize("kind", IDENTITY_KEYS)
def test_jede_form_braucht_alle_ihre_felder(kind: str) -> None:
    """Der Umzug behält eine Zeile nur mit allen Feldern aus `IDENTITY_KEYS`."""
    complete = {"kind": kind, **_COMPLETE_VALUES[kind]}

    assert keeps_its_identity(complete) is True
    for field in IDENTITY_KEYS[kind]:
        assert keeps_its_identity({**complete, field: None}) is False, field


def test_eine_neue_form_gilt_ohne_weitere_stelle(monkeypatch) -> None:
    """Eine Form, die nur in `IDENTITY_KEYS` steht, kennt der Umzug bereits.

    Eine eigene Aufzählung im Umzug hätte sie vergessen und jede Zeile dieser
    Form abgelehnt.
    """
    monkeypatch.setitem(IDENTITY_KEYS, "fund", ("fund_code",))

    assert keeps_its_identity({"kind": "fund", "fund_code": "A1"}) is True
    assert keeps_its_identity({"kind": "fund", "fund_code": None}) is False


@pytest.mark.parametrize("kind", IDENTITY_KEYS)
def test_das_schema_verlangt_dieselben_felder(tmp_path, kind: str) -> None:
    """Die Formregel im Schema und `IDENTITY_KEYS` sagen dasselbe.

    Ihr Wortlaut steht fest im DDL, weil der Umzug ihn mit dem gespeicherten
    vergleicht. Dieser Test hält beide zusammen.
    """
    path = str(tmp_path / "formen.db")
    init_db(path)
    complete = {"symbol": "X", "first_seen": "2026-01-01", "kind": kind, **_COMPLETE_VALUES[kind]}

    def insert(values: dict[str, str | None]) -> None:
        with sqlite3.connect(path) as connection:
            connection.execute(
                f"INSERT INTO instruments ({', '.join(values)}) "
                f"VALUES ({', '.join('?' * len(values))})",
                tuple(values.values()),
            )

    for field in IDENTITY_KEYS[kind]:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            insert({**complete, field: None})
    insert(complete)


def test_der_start_ergaenzt_alle_identitaetsspalten(tmp_path) -> None:
    """Auch ein Bestand, der auf die Bestätigung wartet, wird lesbar."""
    path = str(tmp_path / "wartet.db")
    _legacy_database(path, [("VTI", None)])

    assert init_db(path) is True, "die Zeile ginge verloren, also wird gefragt"

    with _connect(path) as connection:
        columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(instruments)")
        }
        assert plan_migration(connection).needs_confirmation is True
    assert set(IDENTITY_COLUMNS) <= columns


@pytest.mark.parametrize(
    ("kind", "values"),
    [
        ("pair", {"symbol": "BTC-EUR", "base": "BTC", "quote_currency": "EUR"}),
        ("isin_only", {"symbol": "DE0001102531", "isin": "DE0001102531"}),
    ],
    ids=["waehrungspaar", "nur-isin"],
)
def test_die_anderen_identitaetsformen_ueberleben_die_vorschau(
    tmp_path, kind: str, values: dict
) -> None:
    """Paar und reine ISIN sind vollständige Identitäten, keine Altlasten."""
    path = str(tmp_path / "heute.db")
    assert init_db(path) is False

    columns = ", ".join(["kind", *values])
    placeholders = ", ".join("?" * (len(values) + 1))
    with sqlite3.connect(path) as connection:
        connection.execute(
            f"INSERT INTO instruments ({columns}, first_seen) "
            f"VALUES ({placeholders}, '2026-08-31T00:00:00+00:00')",
            (kind, *values.values()),
        )

    with _connect(path) as connection:
        plan = plan_migration(connection)

    assert plan.rejected == (), (
        f"eine {kind}-Identität soll den Umzug überleben, nicht ihn auslösen: "
        f"{[rejection.reason for rejection in plan.rejected]}"
    )
    assert plan.needs_migration is False
    assert plan.unchanged == 1
