"""T-98: Länder- und Sektorgewichtung von der Quelle bis zur API.

Alle Anteile sind erfunden. Geprüft wird der Weg über die echten Bausteine:
justETF-Anbindung, Plugin-Adapter, Datenbank und REST.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from stockinfo_plugin import FieldSpec, MetadataSource, Reading, Unit, Weight

import app.providers.justetf_provider as justetf_module
from app.container import get_cached_quote_service
from app.details import definitions_for
from app.main import app
from app.persistence.db import init_db
from app.persistence.repository import QuoteRepository
from app.plugin_adapters import MetadataAdapter
from app.plugins.justetf_metadata import JustEtfMetadataPlugin
from app.providers.justetf_provider import JustEtfProvider
from app.services.quote_cache import CachedQuoteService
from tests.boundaries import empty_daily_sync
from tests.test_quote_cache import FakeQuoteService, _now, _response

ISIN = "IE00B3RBWM25"
OVERVIEW = {
    "name": "Erfundener Fonds",
    "ter": 0.2,
    "countries": [
        {"name": "Japan", "percentage": 6.0},
        {"name": "United States", "percentage": 70.0},
        {"name": "Other", "percentage": 24.0},
    ],
    "sectors": [
        {"name": "Technology", "percentage": 35.5},
        {"name": "Other", "percentage": 64.5},
    ],
    "holdings_date": "30/10/2026",
}
COUNTRIES = [
    {"name": "United States", "percentage": 70.0},
    {"name": "Japan", "percentage": 6.0},
]


@pytest.fixture
def overview(monkeypatch) -> dict:
    """justETF ohne Netz: gibt eine Kopie der Antwort zurück, die ein Test ändern darf."""
    answer = dict(OVERVIEW)
    monkeypatch.setattr(
        justetf_module.justetf_scraping, "get_etf_overview", lambda isin, **options: answer
    )
    return answer


@pytest.fixture
def client(tmp_path, overview):
    """Die API über einer Datenbank, in der ein ETF mit seiner Gewichtung steht."""
    path = str(tmp_path / "allocations.db")
    init_db(path)
    repository = QuoteRepository(path)
    plugin = JustEtfMetadataPlugin()
    repository.detail_catalog(definitions_for(plugin))
    response = _response(_now())
    response.detail_readings = MetadataAdapter(plugin, "XETR").fetch_etf(ISIN).detail_readings
    repository.save_quote(response)
    service = CachedQuoteService(FakeQuoteService(response), repository, 6, empty_daily_sync(repository))
    app.dependency_overrides[get_cached_quote_service] = lambda: service
    yield TestClient(app)
    app.dependency_overrides.pop(get_cached_quote_service)


def _instrument(client: TestClient) -> dict:
    return client.get("/instruments").json()[0]


def _patch(client: TestClient, value: object):
    listing_id = _instrument(client)["listing_id"]
    return client.patch(
        f"/instruments/by-id/{listing_id}/details", json={"countries": {"value": value}}
    )


def test_die_api_nennt_anteile_quelle_und_stand(client) -> None:
    countries = _instrument(client)["details"]["countries"]

    assert countries["value"] == COUNTRIES
    assert (countries["unit"], countries["origin"], countries["source"]) == ("percent", "provider", "justetf")
    # Der Stichtag der Bestände, nicht der Tag des Abrufs.
    assert countries["as_of"] == "2026-10-30"
    assert client.get(f"/quote/{ISIN}").json()["details"]["sectors"]["value"] == [
        {"name": "Technology", "percentage": 35.5}
    ]


def test_eine_eigene_gewichtung_gilt_vor_der_quelle(client) -> None:
    own = [{"name": "Austria", "percentage": 10}, {"name": "Japan", "percentage": 90}]

    patched = _patch(client, own)

    assert patched.status_code == 200, patched.text
    countries = _instrument(client)["details"]["countries"]
    assert [entry["name"] for entry in countries["value"]] == ["Japan", "Austria"]
    assert (countries["origin"], countries["source"], countries["shadowed"]) == ("manual", None, False)
    assert client.get(f"/quote/{ISIN}").json()["details"]["countries"]["origin"] == "manual"

    # Ohne eigene Gewichtung gilt wieder die der Quelle.
    assert _patch(client, None).status_code == 200
    assert _instrument(client)["details"]["countries"]["value"] == COUNTRIES


@pytest.mark.parametrize(
    "value",
    [
        pytest.param([], id="leer"),
        pytest.param("Japan", id="text"),
        pytest.param([{"name": " ", "percentage": 5}], id="ohne-namen"),
        pytest.param([{"name": "Japan", "percentage": 0}], id="null-prozent"),
        pytest.param([{"name": "Japan", "percentage": 60}, {"name": "Japan", "percentage": 5}], id="doppelt"),
        pytest.param([{"name": "Japan", "percentage": 60}, {"name": "India", "percentage": 60}], id="ueber-100"),
    ],
)
def test_eine_unbrauchbare_gewichtung_wird_abgelehnt(client, value) -> None:
    rejected = _patch(client, value)

    assert rejected.status_code == 422
    assert rejected.json() == {"code": "detail_weights_required", "params": {"field": "countries"}}
    assert _instrument(client)["details"]["countries"]["origin"] == "provider"


def test_eine_gewichtung_passt_nicht_in_ein_zahlenfeld(client) -> None:
    listing_id = _instrument(client)["listing_id"]
    rejected = client.patch(
        f"/instruments/by-id/{listing_id}/details", json={"ter": {"value": COUNTRIES}}
    )
    assert rejected.json()["code"] == "detail_number_required"


def test_justetf_wird_je_etf_genau_einmal_gefragt(monkeypatch) -> None:
    """Frage q-25: ein Abruf. Die vollen Listen kosteten zwei weitere.

    Auch der Gettex-Kurs käme per Extra-Abruf mit und würde verworfen; der
    Kurs stammt von yfinance.
    """
    invocations: list[dict] = []

    def record(isin: str, **options: object) -> dict:
        invocations.append(options)
        return OVERVIEW

    monkeypatch.setattr(justetf_module.justetf_scraping, "get_etf_overview", record)

    JustEtfProvider().fetch_etf(ISIN)

    assert invocations == [{"include_gettex": False, "expand_allocations": False}]


@pytest.mark.parametrize(
    "broken",
    [
        pytest.param({"countries": [], "sectors": None}, id="keine-angabe"),
        pytest.param({"countries": [{"name": "Other", "percentage": 100.0}], "sectors": []}, id="nur-rest"),
        pytest.param({"countries": [{"name": "Japan"}], "sectors": "x"}, id="fremder-aufbau"),
    ],
)
def test_ohne_brauchbare_gewichtung_bleiben_die_uebrigen_werte(overview, broken) -> None:
    overview.update(broken)

    readings = MetadataAdapter(JustEtfMetadataPlugin(), "XETR").fetch_etf(ISIN).detail_readings["justetf"]

    assert readings["ter"]["value"] == 0.2
    assert not {"countries", "sectors"} & set(readings)


def test_ein_unlesbarer_stichtag_kostet_nur_den_stichtag(overview) -> None:
    overview["holdings_date"] = "Oktober"

    readings = MetadataAdapter(JustEtfMetadataPlugin(), "XETR").fetch_etf(ISIN).detail_readings["justetf"]

    assert readings["countries"]["value"] == COUNTRIES
    assert "as_of" not in readings["countries"]


def test_gewichtungen_gelten_nur_fuer_etfs() -> None:
    by_name = {entry.name: entry for entry in definitions_for(JustEtfMetadataPlugin())}

    assert by_name["countries"].kind == "weights"
    assert by_name["countries"].applies("etf", "listed")
    assert not by_name["countries"].applies("etc", "listed")


def test_ein_fremdes_plugin_deklariert_eigene_gewichtungen() -> None:
    class RegionSource(MetadataSource):
        name = "regions"
        SUPPORTED_TYPES = frozenset({"etf"})
        SUPPORTED_KINDS = frozenset({"listed"})
        FIELDS = (FieldSpec("regions", kind="weights", unit=Unit.PERCENT, label_en="Regions"),)

        def handles(self, request) -> bool:
            return True

        def fetch(self, request) -> list[Reading]:
            return [Reading("regions", (Weight("Asia", 40.0),), Unit.PERCENT, self.name, as_of=date(2026, 1, 2))]

    readings = MetadataAdapter(RegionSource(), "XETR").fetch_etf(ISIN).detail_readings["regions"]
    assert readings["regions.regions"] == {
        "value": [{"name": "Asia", "percentage": 40.0}], "currency": None, "as_of": "2026-01-02",
    }


def test_gewichtungen_sind_immer_prozente() -> None:
    class RatioSource(MetadataSource):
        name = "ratio"
        FIELDS = (FieldSpec("countries", kind="weights", unit=Unit.RATIO, label_en="Countries"),)

    with pytest.raises(ValueError, match="Prozent"):
        definitions_for(RatioSource())
