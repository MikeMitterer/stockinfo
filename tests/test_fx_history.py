"""Historische Wechselkurse: Quelle, Dienst und Route (T-181)."""

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from stockinfo_plugin import (
    FxHistoryRequest,
    FxPoint,
    FxRequest,
    FxSeries,
    NotFound,
    NotResponsible,
    Unavailable,
)

from app.container import get_fx_history_service
from app.main import app
from app.persistence.db import init_db
from app.persistence.repository import QuoteRepository
from app.plugin_adapters import FxAdapter
from app.plugins.bundesbank_fx import BundesbankPlugin
from app.providers.base import SourceAnswer
from app.services.fx_history import FxHistoryService
from app.services.fx_service import FxPairNotFoundError, FxUnavailableError


def _answer(title: str, *rows: str) -> str:
    """So antwortet die Bundesbank wirklich: Kopfzeilen, Kurse, Kommentare."""
    return "\n".join(
        [
            '\ufeff"",BBEX3.D.X,BBEX3.D.X_FLAGS',
            f'"",Exchange rates / {title} ... / Country,',
            'Comment (in english),"Until 1949, DEM 1 = USD 0.30.",',
            "last update,2023-09-20 14:35:36,",
            *rows,
            '"",Comment on 1973-03-02: Frankfurt exchange closed from 2 to 16 March 1973.,',
        ]
    )


ANSWERS = {
    "D.USD.EUR": _answer(
        "EUR 1 = USD",
        "1999-01-01,.,No value available",
        "1999-01-04,1.1789,",
        "1999-01-05,1.1790,",
    ),
    "D.CHF.EUR": _answer("EUR 1 = CHF", "1999-01-04,1.6168,"),
    "D.AUD.EUR": _answer("EUR 1 = AUD", "1999-01-04,1.9100,"),
    "D.USD.DEM": _answer("USD 1 = DEM", "1998-12-29,1.6700,", "1998-12-30,1.6730,"),
    "D.CHF.DEM": _answer("CHF 100 = DEM", "1998-12-30,122.200,"),
}


@pytest.fixture
def bundesbank(monkeypatch: pytest.MonkeyPatch) -> BundesbankPlugin:
    """Die Quelle mit den Antworten aus `ANSWERS` statt eines Netzzugriffs."""

    def fake_get(url: str, params: dict[str, str], **_: object) -> httpx.Response:
        request = httpx.Request("GET", url)
        # Ohne `lang=en` antwortet sie mit Semikolon und Dezimalkomma.
        assert params == {"lang": "en"}
        for key, body in ANSWERS.items():
            if key in url:
                return httpx.Response(200, text=body, request=request)
        return httpx.Response(404, request=request)

    monkeypatch.setattr("app.plugins.bundesbank_fx.httpx.get", fake_get)
    return BundesbankPlugin()


def _series(source: BundesbankPlugin, base: str, quote: str) -> FxSeries:
    answer = source.fetch_rate_history(FxHistoryRequest(base=base, quote=quote))
    assert isinstance(answer, FxSeries), answer
    return answer


def test_vor_1999_vertritt_die_dmark_den_euro_und_ist_so_gekennzeichnet(bundesbank) -> None:
    points = _series(bundesbank, "USD", "EUR").points

    assert [(point.day, point.origin, point.substitute_currency) for point in points] == [
        (date(1998, 12, 29), "bundesbank", "DEM"),
        (date(1998, 12, 30), "bundesbank", "DEM"),
        (date(1999, 1, 4), "ecb", None),
        (date(1999, 1, 5), "ecb", None),
    ]
    # 1,6730 DM je Dollar, geteilt durch 1,95583 DM je Euro.
    assert points[1].rate == pytest.approx(1.6730 / 1.95583)
    assert points[2].rate == pytest.approx(1 / 1.1789)


def test_die_gegenrichtung_ist_der_kehrwert(bundesbank) -> None:
    points = _series(bundesbank, "EUR", "USD").points

    assert points[1].rate == pytest.approx(1.95583 / 1.6730)
    assert points[2].rate == 1.1789


def test_ein_paar_ohne_euro_ist_vor_1999_keine_ersatzreihe(bundesbank) -> None:
    """Die Bundesbank notiert den Franken je 100, den Dollar je 1."""
    points = _series(bundesbank, "USD", "CHF").points

    assert [(point.day, point.substitute_currency) for point in points] == [
        (date(1998, 12, 30), None),
        (date(1999, 1, 4), None),
    ], "nur Tage, an denen beide Währungen notieren"
    assert points[0].rate == pytest.approx(1.6730 / 1.22200)
    assert points[1].rate == pytest.approx(1.6168 / 1.1789)


def test_ohne_dmark_notiz_beginnt_die_reihe_1999(bundesbank) -> None:
    assert _series(bundesbank, "AUD", "EUR").points[0].day == date(1999, 1, 4)


def test_eine_unbekannte_waehrung_ist_kein_ausfall(bundesbank) -> None:
    answer = bundesbank.fetch_rate_history(FxHistoryRequest(base="UYU", quote="EUR"))

    assert isinstance(answer, NotFound)


@pytest.mark.parametrize("broken", ["D.USD.EUR", "D.USD.DEM"])
def test_faellt_eine_haelfte_aus_gibt_es_keine_verkuerzte_reihe(
    bundesbank, monkeypatch: pytest.MonkeyPatch, broken: str
) -> None:
    """Eine Reihe ab 1999 sähe vollständig aus und läge so im Cache."""
    monkeypatch.setitem(ANSWERS, broken, "<html>Wartung</html>")

    answer = bundesbank.fetch_rate_history(FxHistoryRequest(base="USD", quote="EUR"))

    assert isinstance(answer, Unavailable), answer


def test_den_aktuellen_kurs_ueberlaesst_die_quelle_den_anderen(bundesbank) -> None:
    request = FxRequest(base="USD", quote="EUR")

    assert bundesbank.handles(request) is False
    assert isinstance(bundesbank.fetch_rate(request), NotResponsible)


# ─── Dienst ───────────────────────────────────────────────────────────────────


def _point(day: str, rate: float, substitute: str | None = None) -> FxPoint:
    return FxPoint(date.fromisoformat(day), rate, origin="bank", substitute_currency=substitute)


SERIES = FxSeries(
    base="USD",
    quote="EUR",
    points=(
        _point("1998-10-30", 0.80, "DEM"),
        _point("1998-12-29", 0.81, "DEM"),
        _point("1998-12-30", 0.82, "DEM"),
        _point("1999-01-04", 0.83),
        _point("1999-01-05", 0.84),
    ),
)


class FakeProvider:
    name = "fake"

    def __init__(self, answer: SourceAnswer[FxSeries]) -> None:
        self.answer = answer
        self.calls = 0

    def fetch_fx_history(self, base: str, quote: str) -> SourceAnswer[FxSeries]:
        self.calls += 1
        return self.answer


@pytest.fixture
def repository(tmp_path: Path) -> QuoteRepository:
    path = str(tmp_path / "fx.db")
    init_db(path)
    return QuoteRepository(path)


def _service(repository: QuoteRepository, *providers: FakeProvider, ttl_hours: int = 6):
    return FxHistoryService(providers, repository, ttl_hours)


def test_je_monat_gilt_der_letzte_kurs_und_luecken_stehen_dabei(repository) -> None:
    history = _service(repository, FakeProvider(SourceAnswer(SERIES))).get_history("usd", "eur")

    assert [(point.date, point.rate) for point in history.points] == [
        ("1998-10-30", 0.80),
        ("1998-12-30", 0.82),
        ("1999-01-05", 0.84),
    ]
    assert history.missing_months == ["1998-11"]
    assert (history.first_date, history.last_date) == ("1998-10-30", "1999-01-05")
    assert (history.source, history.interval) == ("fake", "month")
    assert [
        (segment.first_date, segment.last_date, segment.origin, segment.substitute_currency)
        for segment in history.segments
    ] == [
        ("1998-10-30", "1998-12-30", "bank", "DEM"),
        ("1999-01-04", "1999-01-05", "bank", None),
    ]


def test_das_zeitfenster_kuerzt_die_punkte_aber_nicht_die_reichweite(repository) -> None:
    history = _service(repository, FakeProvider(SourceAnswer(SERIES))).get_history(
        "USD", "EUR", interval="day", start=date(1998, 12, 30), end=date(1999, 1, 4)
    )

    assert [point.date for point in history.points] == ["1998-12-30", "1999-01-04"]
    assert history.missing_months == []
    assert history.first_date == "1998-10-30"


def test_ein_fenster_ausserhalb_der_reichweite_ist_leer(repository) -> None:
    history = _service(repository, FakeProvider(SourceAnswer(SERIES))).get_history(
        "USD", "EUR", start=date(1950, 1, 1), end=date(1950, 12, 31)
    )

    assert (history.points, history.missing_months) == ([], [])
    assert history.first_date == "1998-10-30"


def test_der_zweite_abruf_kommt_aus_dem_cache(repository) -> None:
    provider = FakeProvider(SourceAnswer(SERIES))
    service = _service(repository, provider)

    fresh, cached = service.get_history("USD", "EUR"), service.get_history("USD", "EUR")

    assert provider.calls == 1
    assert (fresh.cached, cached.cached, cached.stale) == (False, True, False)
    assert cached.model_copy(update={"cached": False}) == fresh


def test_bei_einem_ausfall_bleibt_die_gespeicherte_reihe(repository) -> None:
    _service(repository, FakeProvider(SourceAnswer(SERIES))).get_history("USD", "EUR")
    disturbed = FakeProvider(SourceAnswer(disturbed=True))

    history = _service(repository, disturbed, ttl_hours=0).get_history("USD", "EUR")

    assert (history.cached, history.stale, len(history.points)) == (True, True, 3)


def test_nichttreffer_und_ausfall_sind_verschiedene_fehler(repository) -> None:
    silent, disturbed = FakeProvider(SourceAnswer()), FakeProvider(SourceAnswer(disturbed=True))

    with pytest.raises(FxPairNotFoundError):
        _service(repository, silent).get_history("USD", "EUR")
    with pytest.raises(FxUnavailableError):
        _service(repository, silent, disturbed).get_history("USD", "EUR")


def test_die_naechste_quelle_springt_ein(repository) -> None:
    history = _service(
        repository, FakeProvider(SourceAnswer()), FakeProvider(SourceAnswer(SERIES))
    ).get_history("USD", "EUR")

    assert len(history.points) == 3


@pytest.mark.parametrize(
    "points",
    [
        (),
        (_point("1999-01-05", 0.84), _point("1999-01-04", 0.83)),
        (_point("1999-01-04", 0.0),),
    ],
    ids=["leer", "unsortiert", "null"],
)
def test_eine_unbrauchbare_reihe_gilt_als_stoerung(points: tuple[FxPoint, ...]) -> None:
    class Broken:
        name = "broken"

        def fetch_rate_history(self, request: FxHistoryRequest) -> FxSeries:
            return FxSeries(base=request.base, quote=request.quote, points=points)

    answer = FxAdapter(Broken(), "XETR").fetch_fx_history("USD", "EUR")

    assert (answer.is_hit, answer.disturbed) == (False, True)


# ─── Route ────────────────────────────────────────────────────────────────────


@pytest.fixture
def client(repository) -> Iterator[TestClient]:
    service = _service(repository, FakeProvider(SourceAnswer(SERIES)))
    app.dependency_overrides[get_fx_history_service] = lambda: service
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_die_route_reicht_fenster_und_schrittweite_durch(client: TestClient) -> None:
    response = client.get("/fx/history?base=usd&quote=eur&interval=day&from=1999-01-01&to=1999-01-04")

    assert response.status_code == 200, response.text
    assert response.json()["points"] == [{"date": "1999-01-04", "rate": 0.83}]


@pytest.mark.parametrize(
    "query",
    ["base=EURO&quote=USD", "base=USD&quote=EUR&interval=week", "base=USD&quote=EUR&from=gestern"],
)
def test_die_route_weist_unbrauchbare_angaben_ab(client: TestClient, query: str) -> None:
    assert client.get(f"/fx/history?{query}").status_code == 422


def test_eine_waehrung_mit_sich_selbst_hat_keine_reihe(client: TestClient) -> None:
    response = client.get("/fx/history?base=EUR&quote=EUR")

    assert (response.status_code, response.json()["code"]) == (404, "fx_pair_not_found")
