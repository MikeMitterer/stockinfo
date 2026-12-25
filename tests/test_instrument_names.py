"""Der Name eines Papiers — von der Quelle bis in die Datenbank (T-167).

OpenFIGI löst eine ISIN als Erstes auf und schreibt Namen groß und gekürzt.
Yahoo nennt beim Kursabruf den lesbaren Namen; er hat Vorrang, sobald es ihn
gibt. Gemessen wird der gespeicherte Name nach echten Aufrufen der API, nur der
Anbieter selbst ist ersetzt.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from stockinfo_plugin import ListedIdentity, Resolved
from stockinfo_plugin.sources import Resolver

import app.providers.yfinance_provider as yfinance_module
from app.container import get_cached_quote_service
from app.main import app
from app.plugin_adapters import QuoteAdapter, ResolverAdapter
from app.plugins.yfinance_quotes import YFinancePlugin
from app.resolver import CompositeResolver
from tests.boundaries import wire_real_chain
from tests.raw_database import raw_database

ISIN = "IE00B4L5Y983"
SHOUTED = "ISHARES CORE MSCI WORLD"
READABLE = "iShares Core MSCI World UCITS ETF USD (Acc)"


class _ShoutingResolver(Resolver):
    """Antwortet wie OpenFIGI: richtige Identität, Name groß und gekürzt."""

    name = "shouting"
    api_version = 2
    SUPPORTED_KINDS = frozenset({"listed"})
    SUPPORTED_TYPES = frozenset({"etf"})

    def handles(self, request) -> bool:
        return True

    def resolve(self, request):
        return Resolved(
            identity=ListedIdentity(ticker="EUNL", mic="XETR", isin=request.isin),
            name=SHOUTED,
            instrument_type="etf",
        )


@pytest.fixture
def yahoo_info(monkeypatch) -> dict:
    """Was Yahoo über das Papier sagt; der Test ändert es zwischen zwei Abrufen."""
    info: dict = {}

    class FakeTicker:
        fast_info = type(
            "FastInfo", (), {"last_price": 131.24, "currency": "EUR", "quote_type": "ETF"}
        )()
        isin = ISIN

        def get_info(self) -> dict:
            return dict(info)

    monkeypatch.setattr(yfinance_module.yf, "Ticker", lambda symbol: FakeTicker())
    return info


@pytest.fixture
def chain(tmp_path: Path):
    """Die echte Kette über einer frischen Datei, mit dem echten Yahoo-Plugin."""
    service, repository = wire_real_chain(
        str(tmp_path / "names.db"),
        QuoteAdapter(YFinancePlugin(), "XETR"),
        CompositeResolver(ResolverAdapter(_ShoutingResolver(), "XETR")),
    )
    app.dependency_overrides[get_cached_quote_service] = lambda: service
    yield TestClient(app), repository
    app.dependency_overrides.clear()


@pytest.fixture
def client(chain) -> TestClient:
    return chain[0]


@pytest.fixture
def stored_name(chain) -> Callable[[], str]:
    """Liest den Namen aus der Datenbank, ohne einen neuen Abruf auszulösen."""

    def read() -> str:
        with raw_database(chain[1]) as connection:
            return connection.execute("SELECT name FROM instruments").fetchone()["name"]

    return read


def test_der_lange_name_der_kursquelle_gewinnt(client, stored_name, yahoo_info) -> None:
    yahoo_info["longName"] = READABLE

    assert client.get(f"/quote/{ISIN}").json()["name"] == READABLE
    assert stored_name() == READABLE


@pytest.mark.parametrize(
    "info",
    [{}, {"longName": "   "}, {"shortName": "iShsIII-Core MSCI World U.ETF R"}],
    ids=["kein-name", "leerraum", "nur-kurzname"],
)
def test_ohne_langen_namen_gilt_der_aus_der_aufloesung(client, yahoo_info, info) -> None:
    yahoo_info.update(info)

    response = client.get(f"/quote/{ISIN}")

    assert response.status_code == 200, response.text
    assert response.json()["name"] == SHOUTED


def test_aktualisieren_holt_den_lesbaren_namen_und_behaelt_ihn(
    client, stored_name, yahoo_info
) -> None:
    client.get(f"/quote/{ISIN}")
    assert stored_name() == SHOUTED

    yahoo_info["longName"] = READABLE
    assert client.post(f"/refresh/{ISIN}").status_code == 200
    assert stored_name() == READABLE

    # Yahoo beantwortet die Kursfrage auch dann, wenn seine Stammdaten fehlen.
    yahoo_info.clear()
    assert client.post(f"/refresh/{ISIN}").status_code == 200
    assert stored_name() == READABLE
