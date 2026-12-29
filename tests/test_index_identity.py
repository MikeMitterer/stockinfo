"""Indizes aufnehmen und ihre Tagesreihe liefern (T-173).

Ersetzt ist nur das Netz: `yf.Search` und `yf.Ticker`. Resolver, Plugins,
Adapter, Dienste, Datenbank und Router sind die echten. Alle Kurse hier sind
erfunden; die Reihen von MSCI dürfen nicht ins Repo.
"""

import sqlite3
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.container import (
    get_cached_quote_service,
    get_daily_history_service,
    get_intake_service,
)
from app.main import app
from app.persistence.db import SCHEMA_VERSION, connect_read_only, get_connection, init_db
from app.plugin_adapters import DailyAdapter, QuoteAdapter, ResolverAdapter
from app.plugins.exchange_support import ONLINE_MICS
from app.plugins.yahoo_search_resolver import YahooSearchResolverPlugin
from app.plugins.yfinance_quotes import YFinancePlugin
from app.resolver import CompositeResolver
from app.services.daily_history import DailyHistoryService
from app.services.intake_service import IntakeService
from tests.boundaries import wire_real_chain

ACWI = "^892400-USD-STRD"
WORLD = "^990100-USD-STRD"
SMI = "^SSMI"
FIRST_DAY = date(1988, 1, 1)


class _Market:
    """Was Yahoo je Symbol sagt; ein Test ändert es zwischen zwei Abrufen."""

    def __init__(self) -> None:
        self.names: dict[str, str | None] = {
            ACWI: "MSCI ACWI", WORLD: "MSCI WORLD", "FTSEMIB.MI": "FTSE MIB Index"
        }
        self.short_names: dict[str, str] = {}
        self.quote_types: dict[str, str] = {}
        self.info_fails = False
        self.currencies: dict[str, str | None] = {
            ACWI: None, WORLD: None, "FTSEMIB.MI": "EUR", SMI: "CHF"
        }
        self.closes = {FIRST_DAY: 100.0, date.today() - timedelta(days=1): 1080.0}

    def search(self, term: str) -> object:
        quotes = [
            {
                "symbol": symbol,
                "quoteType": self.quote_types.get(symbol, "INDEX"),
                "exchange": "MSC",
                "longname": name,
            }
            for symbol, name in self.names.items()
            if symbol == term
        ]
        return type("SearchResult", (), {"quotes": quotes})()

    def ticker(self, symbol: str) -> object:
        market = self

        class Ticker:
            fast_info = type("FastInfo", (), {
                "last_price": 1083.36,
                "currency": market.currencies[symbol],
                "quote_type": "INDEX",
            })()
            isin = "-"

            def get_info(self) -> dict:
                if market.info_fails:
                    raise ConnectionError("Netz weg")
                return {
                    "longName": None if symbol == SMI else market.names[symbol],
                    "shortName": market.short_names.get(symbol),
                }

            def history(self, start: str | None = None, **_: object) -> pd.DataFrame:
                days = [day for day in market.closes if start is None or day.isoformat() >= start]
                return pd.DataFrame(
                    {"Close": [market.closes[day] for day in days]}, index=pd.to_datetime(days)
                )

        return Ticker()


@pytest.fixture
def market(monkeypatch) -> _Market:
    market = _Market()
    monkeypatch.setattr("app.resolver.yf.Search", market.search)
    monkeypatch.setattr("app.providers.yfinance_provider.yf.Ticker", market.ticker)
    return market


@pytest.fixture
def client(tmp_path: Path, market: _Market) -> Iterator[TestClient]:
    quotes, repository = wire_real_chain(
        str(tmp_path / "index.db"),
        QuoteAdapter(YFinancePlugin(), "XETR"),
        CompositeResolver(ResolverAdapter(YahooSearchResolverPlugin(), "XETR")),
    )
    daily = DailyHistoryService(repository, DailyAdapter(YFinancePlugin(), "XETR"), quotes)
    app.dependency_overrides[get_cached_quote_service] = lambda: quotes
    app.dependency_overrides[get_daily_history_service] = lambda: daily
    app.dependency_overrides[get_intake_service] = lambda: IntakeService(
        quotes, ONLINE_MICS, "XETR"
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.parametrize(("symbol", "name"), [(ACWI, "MSCI ACWI"), (WORLD, "MSCI WORLD")])
def test_ein_msci_index_wird_als_index_aufgenommen(client, symbol, name) -> None:
    response = client.post(
        "/instruments/intake", json={"identifier": symbol, "check_exchange": True}
    )

    assert response.status_code == 201, response.text
    [stored] = client.get("/instruments").json()
    assert stored["identity"] == {"kind": "index", "index_symbol": symbol}
    assert (stored["type"], stored["name"]) == ("index", name)
    assert (stored["latest_price"], stored["latest_currency"]) == (1083.36, "USD")


@pytest.mark.parametrize("search_name", [None, "", SMI])
def test_ohne_namen_in_der_suche_gilt_der_name_der_einzelabfrage(
    client, market, search_name
) -> None:
    """Zum SMI nennt die Suche keinen brauchbaren Namen, die Einzelabfrage schon."""
    market.names[SMI] = search_name
    market.short_names[SMI] = "SMI            PR"

    response = client.post("/instruments/intake", json={"identifier": SMI})

    assert response.status_code == 201, response.text
    [stored] = client.get("/instruments").json()
    assert (stored["type"], stored["name"]) == ("index", "SMI PR")
    assert stored["latest_currency"] == "CHF"


def test_ein_ausfall_der_einzelabfrage_ist_kein_eingabefehler(client, market) -> None:
    market.names[SMI] = None
    market.info_fails = True

    response = client.post("/instruments/intake", json={"identifier": SMI})

    assert response.status_code == 502, response.text
    assert response.json()["code"] == "quote_unavailable"


def test_ein_index_ohne_jeden_namen_wird_abgewiesen(client, market) -> None:
    market.names[SMI] = None

    response = client.post("/instruments/intake", json={"identifier": SMI})

    assert response.status_code == 400, response.text
    assert client.get("/instruments").json() == []


SYMBOL_ROUTES = [
    ("GET", "/quote?symbol={}"),
    ("GET", "/quote/by-symbol/{}/daily"),
    ("GET", "/quote/by-symbol/{}/history"),
    ("POST", "/refresh/by-symbol/{}"),
]


@pytest.mark.parametrize(("method", "route"), SYMBOL_ROUTES)
@pytest.mark.parametrize(
    ("symbol", "quote_type", "expected"),
    [
        ("NOPE", None, {"code": "symbol_without_exchange_suffix", "params": {"symbol": "NOPE"}}),
        (
            "GC=F",
            "FUTURE",
            {
                "code": "unsupported_instrument_type",
                "params": {"symbol": "GC=F", "instrument_type": "future"},
            },
        ),
    ],
)
def test_alle_symbolwege_lehnen_gleich_ab(  # noqa: PLR0913 - Fixtures und Fälle
    client, market, method, route, symbol, quote_type, expected
) -> None:
    if quote_type:
        market.names[symbol] = "Gold Future"
        market.quote_types[symbol] = quote_type

    response = client.request(method, route.format(quote(symbol)))

    assert (response.status_code, response.json()) == (400, expected)


def test_die_tagesreihe_reicht_bis_zum_beginn_der_quelle(client) -> None:
    client.post("/instruments/intake", json={"identifier": ACWI})

    response = client.get(f"/quote/by-symbol/{ACWI}/daily", params={"period": "max"})

    assert response.status_code == 200, response.text
    points = response.json()
    assert points[0] == {"date": FIRST_DAY.isoformat(), "close": 100.0, "currency": "USD"}
    assert points[-1]["date"] == (date.today() - timedelta(days=1)).isoformat()


def test_die_tagesreihe_wird_nachgezogen(client, market, tmp_path: Path) -> None:
    """Der Stand der Quelle rückt vor, das letzte Datum der Reihe auch."""
    client.post("/instruments/intake", json={"identifier": ACWI})
    daily_url = f"/quote/by-symbol/{ACWI}/daily"
    client.get(daily_url, params={"period": "max"})
    with sqlite3.connect(tmp_path / "index.db") as connection:
        connection.execute(
            "UPDATE daily_meta SET fetched_to = ?",
            ((date.today() - timedelta(days=1)).isoformat(),),
        )
    market.closes[date.today()] = 1090.0

    points = client.get(daily_url, params={"period": "max"}).json()

    assert points[-1] == {"date": date.today().isoformat(), "close": 1090.0, "currency": "USD"}


def test_wiederholte_aufnahme_legt_den_index_nicht_doppelt_an(client) -> None:
    client.post("/instruments/intake", json={"identifier": ACWI})
    again = client.post("/instruments/intake", json={"identifier": ACWI.lower()})

    assert again.status_code == 200, again.text
    assert len(client.get("/instruments").json()) == 1


def test_ein_index_mit_boersenkuerzel_bleibt_ein_index(client) -> None:
    """`FTSEMIB.MI` sieht aus wie ein Listing in Mailand, ist aber keins."""
    # `check_exchange` fragt bei fremden Börsen nach; ein Index hat keine.
    request = {"identifier": "FTSEMIB.MI", "check_exchange": True}
    response = client.post("/instruments/intake", json=request)

    assert response.status_code == 201, response.text
    assert response.json()["identity"] == {"kind": "index", "index_symbol": "FTSEMIB.MI"}
    assert response.json()["latest_currency"] == "EUR"
    assert client.post("/instruments/intake", json=request).status_code == 200
    assert len(client.get("/instruments").json()) == 1


@pytest.mark.parametrize(
    "symbol",
    ["^STOXX50E", "^990100-ABC-STRD", "^990100-USD", "990100-USD-STRD"],
    ids=["ohne-schema", "keine-waehrung", "ohne-variante", "kein-index"],
)
def test_ohne_belegte_waehrung_gibt_es_keinen_kurs(client, market, symbol) -> None:
    """Die Währung kommt aus dem MSCI-Schema oder gar nicht, nie geraten."""
    market.names[symbol] = "Some Index"
    market.currencies[symbol] = None

    response = client.post("/instruments/intake", json={"identifier": symbol})

    assert response.status_code == 502, response.text
    assert client.get("/instruments").json() == []


def test_yahoos_waehrung_geht_vor_der_aus_dem_symbol(client, market) -> None:
    market.currencies[ACWI] = "EUR"

    response = client.post("/instruments/intake", json={"identifier": ACWI})

    assert response.json()["latest_currency"] == "EUR"


# ─── Bestand aus der Zeit vor den Indizes ─────────────────────────────────────

# Der `CHECK` aus Schemafassung 2, wörtlich: Der heutige kennt `index` schon.
_CHECK_WITHOUT_INDEX = """CHECK (
        (kind = 'listed'
            AND ticker IS NOT NULL AND mic IS NOT NULL
            AND base IS NULL AND quote_currency IS NULL)
     OR (kind = 'pair'
            AND base IS NOT NULL AND quote_currency IS NOT NULL
            AND ticker IS NULL AND mic IS NULL AND isin IS NULL)
     OR (kind = 'isin_only'
            AND isin IS NOT NULL
            AND ticker IS NULL AND mic IS NULL
            AND base IS NULL AND quote_currency IS NULL)
    )"""

_STORED_ROWS = [
    ("EUNL.DE", "listed", "EUNL", "XETR", None, None, "IE00B4L5Y983"),
    ("AAPL", "listed", "AAPL", "XNAS", None, None, "US0378331005"),
    ("BTC-EUR", "pair", None, None, "BTC", "EUR", None),
    ("DE0001102531", "isin_only", None, None, None, None, "DE0001102531"),
]


@pytest.fixture
def previous_database(tmp_path: Path) -> str:
    """Eine Datenbank mit Schemafassung 2, je Form ein Papier samt Tageskurs."""
    path = str(tmp_path / "previous.db")
    with sqlite3.connect(path) as connection:
        connection.executescript(f"""
            CREATE TABLE instruments (
                id INTEGER PRIMARY KEY AUTOINCREMENT, isin TEXT UNIQUE, symbol TEXT NOT NULL,
                kind TEXT NOT NULL DEFAULT 'listed', ticker TEXT, mic TEXT, base TEXT,
                quote_currency TEXT, listing_id TEXT, exchange TEXT, name TEXT, type TEXT,
                currency TEXT, provider TEXT, ter REAL, replication TEXT, fund_size REAL,
                volatility REAL, accumulating INTEGER, fund_domicile TEXT, fund_currency TEXT,
                source TEXT, first_seen TEXT NOT NULL, meta_fetched_at TEXT,
                {_CHECK_WITHOUT_INDEX}
            );
            CREATE TABLE daily_closes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                instrument_id INTEGER NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
                date TEXT NOT NULL, close REAL NOT NULL, currency TEXT,
                UNIQUE (instrument_id, date)
            );
            PRAGMA user_version = 2;
        """)
        for number, row in enumerate(_STORED_ROWS, start=1):
            connection.execute(
                "INSERT INTO instruments (symbol, kind, ticker, mic, base, quote_currency, isin,"
                " listing_id, first_seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '2026-09-01')",
                (*row, f"listing-{number}"),
            )
            connection.execute(
                "INSERT INTO daily_closes (instrument_id, date, close, currency)"
                " VALUES (?, '2026-09-01', 10, 'EUR')",
                (number,),
            )
    return path


def _stored_rows(path: str) -> list[tuple]:
    connection = connect_read_only(path)
    try:
        return connection.execute(
            "SELECT i.symbol, i.kind, i.ticker, i.mic, i.base, i.quote_currency, i.isin,"
            " i.listing_id, d.close FROM instruments i"
            " LEFT JOIN daily_closes d ON d.instrument_id = i.id ORDER BY i.id"
        ).fetchall()
    finally:
        connection.close()


def test_ein_vorhandener_bestand_nimmt_nach_dem_start_indizes_auf(previous_database) -> None:
    before = _stored_rows(previous_database)

    needs_confirmation = init_db(previous_database)

    assert needs_confirmation is False
    assert _stored_rows(previous_database) == before
    connection = get_connection(previous_database)
    try:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION == 3
        insert = (
            "INSERT INTO instruments (symbol, kind, index_symbol, isin, first_seen)"
            " VALUES (?, 'index', ?, ?, '2026-12-28')"
        )
        connection.execute(insert, (ACWI, ACWI, None))
        with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
            connection.execute(insert, (ACWI, ACWI, None))
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            connection.execute(insert, (WORLD, WORLD, "DE0001102531"))
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            connection.execute(
                "UPDATE instruments SET index_symbol = 'X' WHERE symbol = 'BTC-EUR'"
            )
        connection.commit()
    finally:
        connection.close()
    # Der nächste Start lässt auch den Index stehen.
    assert init_db(previous_database) is False
    assert [row[0] for row in _stored_rows(previous_database)][-1] == ACWI


def test_die_vorschau_auf_einen_alten_bestand_lehnt_nichts_ab(previous_database) -> None:
    """Auch bevor `init_db` die neue Spalte ergänzt, bleibt jede Form erkannt."""
    from app.persistence.migration_run import preview_migration

    plan = preview_migration(previous_database)

    assert plan.rejected == ()
    assert plan.unchanged == len(_STORED_ROWS)
    assert plan.schema_outdated is True
