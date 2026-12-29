"""Tests für von Hand nachgetragene Kennzahlen (T-09).

Geprüft wird die **Regel**, nicht eine Beispieldatei: Was die Quelle liefert,
gewinnt; ein manueller Wert füllt nur Lücken — und wo er verdeckt wird, sagt
die Antwort das ausdrücklich. Die Eingaben sind deshalb synthetisch und decken
die Fälle ab, an denen sich die Regel entscheidet, nicht einen Datenbestand.
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.container import get_cached_quote_service, get_sources_config
from app.details import TEXT_MAX_LENGTH
from app.main import app
from app.models import (
    OVERRIDE_FIELDS,
    InstrumentOverrides,
    ListedIdentityOut,
    QuoteResponse,
)
from app.persistence.db import init_db
from app.persistence.repository import QuoteRepository
from app.services.quote_cache import CachedQuoteService, apply_overrides
from app.services.quote_service import InstrumentNotFoundError, QuoteUnavailableError
from app.sources_registry import detail_definitions


@pytest.fixture
def repo(tmp_path: Path) -> QuoteRepository:
    """Repository auf einer frisch initialisierten temporären DB."""
    db_path = str(tmp_path / "test.db")
    init_db(db_path)
    return QuoteRepository(db_path)


def _quote(**fields: object) -> QuoteResponse:
    """Ein Kurs mit leeren ETF-Extras — der Fall, für den T-09 gedacht ist."""
    defaults: dict = {
        "identity": ListedIdentityOut(
            ticker="GOLD", mic="XSTU", isin="DE000EWG0LD1"
        ),
        "symbol": "GOLD.SG",
        "exchange": "Stuttgart",
        "name": "EUWAX Gold",
        "type": "etf",
        "currency": "EUR",
        "price": 122.41,
        "quote_time": "2026-08-14T19:55:19+00:00",
        "fetched_at": "2026-08-16T18:33:53+00:00",
    }
    defaults.update(fields)
    return QuoteResponse(**defaults)


# ─── Die Regel ───────────────────────────────────────────────────────────────


def test_manueller_wert_fuellt_eine_luecke() -> None:
    row = apply_overrides({"ter": None, "manual_ter": 0.25})

    assert row["ter"] == 0.25
    assert row["manual_fields"] == ["ter"]
    assert row["shadowed_fields"] == []


def test_quelle_gewinnt_und_der_manuelle_wert_bleibt_sichtbar() -> None:
    # Verdecken ist erlaubt, Verschweigen nicht: Wer 0.25 eingetragen hat und
    # 0.19 sieht, muss erfahren, dass sein Wert noch da ist.
    row = apply_overrides({"ter": 0.19, "manual_ter": 0.25})

    assert row["ter"] == 0.19
    assert row["manual_ter"] == 0.25
    assert row["shadowed_fields"] == ["ter"]
    assert row["manual_fields"] == []


def test_ohne_manuellen_wert_bleibt_alles_wie_es_war() -> None:
    row = apply_overrides({"ter": 0.19, "manual_ter": None})

    assert row["ter"] == 0.19
    assert row["manual_fields"] == []
    assert row["shadowed_fields"] == []


def test_ausschuettend_ist_eine_aussage_keine_luecke() -> None:
    """``False`` bei ``accumulating`` heißt „ausschüttend" — nicht „leer"."""
    row = apply_overrides({"accumulating": False, "manual_accumulating": 1})

    assert row["accumulating"] is False
    assert row["shadowed_fields"] == ["accumulating"]


def test_manuelles_ausschuettend_faellt_nicht_durchs_raster() -> None:
    # Der umgekehrte Fall: Die Quelle weiß nichts, von Hand steht „nein" da.
    # Ein Test auf Wahrheit statt auf `None` würde den Wert hier verschlucken.
    row = apply_overrides({"accumulating": None, "manual_accumulating": 0})

    assert row["accumulating"] is False
    assert row["manual_fields"] == ["accumulating"]


def test_mehrere_kennzahlen_werden_einzeln_entschieden() -> None:
    row = apply_overrides(
        {
            "ter": None,
            "manual_ter": 0.25,
            "volatility": 26.6,
            "manual_volatility": 30.0,
            "accumulating": None,
            "manual_accumulating": None,
        }
    )

    assert row["ter"] == 0.25
    assert row["volatility"] == 26.6
    assert row["manual_fields"] == ["ter"]
    assert row["shadowed_fields"] == ["volatility"]


# ─── Persistenz ──────────────────────────────────────────────────────────────


def test_werte_ueberleben_das_erneute_lesen(repo: QuoteRepository) -> None:
    instrument_id = repo.save_quote(_quote()).instrument_id

    repo.set_overrides(
        instrument_id,
        {"ter": 0.25, "volatility": 30.0, "accumulating": True},
        "2026-08-17T10:00:00+00:00",
    )

    # Geprüft wird, dass die geschriebenen Werte beim Lesen wiederkommen —
    # nicht die exakte Feldmenge des Dicts. Die Override-Tabelle wächst
    # (T-15) um fünf weitere Spalten, die `get_overrides` per `SELECT *`
    # mitliefert; die genaue Feldmenge deckt ab Task 3 ein eigener Test ab.
    stored = repo.get_overrides(instrument_id)
    assert stored is not None
    assert stored["instrument_id"] == instrument_id
    assert stored["ter"] == 0.25
    assert stored["volatility"] == 30.0
    assert stored["accumulating"] == 1
    assert stored["updated_at"] == "2026-08-17T10:00:00+00:00"


def test_werte_lassen_sich_als_schluesselwort_uebergeben(repo: QuoteRepository) -> None:
    """Die öffentliche Signatur heißt englisch — ``values``, nicht ``werte``.

    `repository.py` war die einzige Datei mit deutschen Bezeichnern, und der
    Bruch reichte bis in diese Signatur. Der Dienst darüber
    (`CachedQuoteService.set_overrides`) nennt seinen Parameter ``values`` und
    reicht ihn heute nur positionell weiter; wer ihn einmal benennt, bekäme
    sonst ein `TypeError`.
    """
    instrument_id = repo.save_quote(_quote()).instrument_id

    repo.set_overrides(
        instrument_id, values={"ter": 0.25}, updated_at="2026-08-17T10:00:00+00:00"
    )

    stored = repo.get_overrides(instrument_id)
    assert stored is not None
    assert stored["ter"] == 0.25


def test_ein_kurs_update_ruehrt_die_manuellen_werte_nicht_an(
    repo: QuoteRepository,
) -> None:
    """Der eigentliche Zweck der getrennten Tabelle.

    Der Hintergrund-Refresh schreibt die Instrumentenzeile neu — mit leeren
    ETF-Extras, weil die Quelle für dieses Papier keine liefert. Läge der
    manuelle Wert in derselben Zeile, wäre er danach weg.
    """
    instrument_id = repo.save_quote(_quote()).instrument_id
    repo.set_overrides(instrument_id, {"ter": 0.25}, "2026-08-17T10:00:00+00:00")

    repo.save_quote(_quote(price=124.00, quote_time="2026-08-17T09:00:00+00:00"))

    stored = repo.get_overrides(instrument_id)
    assert stored is not None
    assert stored["ter"] == 0.25

    row = next(
        entry
        for entry in repo.list_instruments_with_latest()
        if entry["id"] == instrument_id
    )
    assert apply_overrides(row)["ter"] == 0.25


def test_alles_leeren_entfernt_die_zeile(repo: QuoteRepository) -> None:
    # Sonst sammeln sich Karteileichen ohne Inhalt.
    instrument_id = repo.save_quote(_quote()).instrument_id
    repo.set_overrides(instrument_id, {"ter": 0.25}, "2026-08-17T10:00:00+00:00")

    repo.set_overrides(instrument_id, {}, "2026-08-17T11:00:00+00:00")

    assert repo.get_overrides(instrument_id) is None


def test_alle_acht_felder_ueberleben_das_erneute_lesen(repo: QuoteRepository) -> None:
    instrument_id = repo.save_quote(_quote()).instrument_id

    repo.set_overrides(
        instrument_id,
        {
            "ter": 0.25,
            "volatility": 30.0,
            "accumulating": True,
            "provider": "iShares",
            "replication": "Physical",
            "fund_size": 129445.0,
            "fund_domicile": "Irland",
            "fund_currency": "USD",
        },
        "2026-08-17T10:00:00+00:00",
    )

    stored = repo.get_overrides(instrument_id)
    assert stored is not None
    assert stored["provider"] == "iShares"
    assert stored["fund_currency"] == "USD"
    assert stored["accumulating"] == 1


def test_alles_leeren_entfernt_die_zeile_auch_bei_acht_feldern(
    repo: QuoteRepository,
) -> None:
    # Sonst sammeln sich Karteileichen ohne Inhalt.
    instrument_id = repo.save_quote(_quote()).instrument_id
    repo.set_overrides(
        instrument_id, {"provider": "iShares"}, "2026-08-17T10:00:00+00:00"
    )

    repo.set_overrides(
        instrument_id, dict.fromkeys(OVERRIDE_FIELDS), "2026-08-17T11:00:00+00:00"
    )

    assert repo.get_overrides(instrument_id) is None


def test_die_liste_bringt_die_manuellen_werte_mit(repo: QuoteRepository) -> None:
    instrument_id = repo.save_quote(_quote()).instrument_id
    repo.set_overrides(
        instrument_id, {"ter": 0.25, "accumulating": False}, "2026-08-17T10:00:00+00:00"
    )

    row = next(
        entry
        for entry in repo.list_instruments_with_latest()
        if entry["id"] == instrument_id
    )

    assert row["manual_ter"] == 0.25
    assert row["manual_accumulating"] == 0


def test_das_loeschen_eines_instruments_nimmt_die_overrides_mit(
    repo: QuoteRepository,
) -> None:
    instrument_id = repo.save_quote(_quote()).instrument_id
    repo.set_overrides(instrument_id, {"ter": 0.25}, "2026-08-17T10:00:00+00:00")

    assert repo.delete_by_symbol("GOLD.SG") is True
    assert repo.get_overrides(instrument_id) is None


# ─── Endpoint ────────────────────────────────────────────────────────────────


class _FakeService:
    """Merkt sich, was geschrieben wurde — der Endpoint soll nur durchreichen."""

    def __init__(self) -> None:
        self.stored: dict = dict.fromkeys(OVERRIDE_FIELDS)

    def get_overrides(self, symbol: str) -> dict:
        if symbol.startswith("XX"):
            raise InstrumentNotFoundError(symbol)
        return dict(self.stored)

    def set_overrides(self, symbol: str, values: dict) -> dict:
        if symbol.startswith("XX"):
            raise InstrumentNotFoundError(symbol)
        self.stored = {field: values.get(field) for field in OVERRIDE_FIELDS}
        return dict(self.stored)


@pytest.fixture
def client() -> Iterator[TestClient]:
    service = _FakeService()
    app.dependency_overrides[get_cached_quote_service] = lambda: service
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_endpoint_schreibt_und_liest(client: TestClient) -> None:
    response = client.put(
        "/instruments/by-symbol/GOLD.SG/overrides",
        json={"ter": 0.25, "volatility": 30.0, "accumulating": True},
    )

    # Geprüft werden die drei geschriebenen Felder, nicht das ganze Dict —
    # das trägt seit T-15 fünf weitere (per Attrappe stets leere) Schlüssel.
    assert response.status_code == 200
    payload = response.json()
    assert payload["ter"] == 0.25
    assert payload["volatility"] == 30.0
    assert payload["accumulating"] is True
    assert client.get("/instruments/by-symbol/GOLD.SG/overrides").json()["ter"] == 0.25


def test_endpoint_leert_weggelassene_felder(client: TestClient) -> None:
    """Der Satz ist vollständig — ein fehlendes Feld heißt „löschen", nicht „unverändert"."""
    client.put(
        "/instruments/by-symbol/GOLD.SG/overrides",
        json={"ter": 0.25, "volatility": 30.0, "accumulating": True},
    )

    response = client.put(
        "/instruments/by-symbol/GOLD.SG/overrides", json={"ter": 0.25}
    )

    # Feldweise statt volle Dict-Gleichheit (s.o.) — aber weiterhin ein
    # echter Nachweis des Löschens: `volatility`/`accumulating` waren gesetzt
    # und müssen jetzt `None` sein, nicht bloß fehlen dürfen sie unverändert.
    payload = response.json()
    assert payload["ter"] == 0.25
    assert payload["volatility"] is None
    assert payload["accumulating"] is None


@pytest.fixture
def real_client(repo: QuoteRepository) -> Iterator[TestClient]:
    """Der Endpoint über dem echten Dienst, mit gespeichertem Papier und Katalog."""
    repo.detail_catalog(detail_definitions(get_sources_config(), get_settings()))
    repo.save_quote(_quote())
    app.dependency_overrides[get_cached_quote_service] = lambda: _service(repo)
    yield TestClient(app)
    app.dependency_overrides.clear()


def _details_path(client: TestClient) -> str:
    """Der Schreibweg über die Listing-ID zum einzigen gespeicherten Papier."""
    (instrument,) = client.get("/instruments").json()
    return f"/instruments/by-id/{instrument['listing_id']}/details"


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("ter", -1, "detail_below_minimum"),
        ("ter", 50, "detail_above_maximum"),  # ein Vertipper, keine TER
        ("ter", 5.1, "detail_above_maximum"),
        ("volatility", -0.1, "detail_below_minimum"),
        ("volatility", 501, "detail_above_maximum"),
        ("fund_size", -1, "detail_below_minimum"),
        ("fund_size", 2_000_001, "detail_above_maximum"),
        ("fund_currency", "Euro", "detail_currency_code_required"),
        ("fund_currency", "usd", "detail_currency_code_required"),
        ("provider", "x" * (TEXT_MAX_LENGTH + 1), "detail_text_required"),
    ],
)
def test_beide_schreibwege_weisen_unsinn_gleich_ab(
    real_client: TestClient, field: str, value: object, code: str
) -> None:
    """Dieselbe Kennung und Grenze, ob einzeln oder als ganzer Satz (T-187)."""
    replaced = real_client.put(
        "/instruments/by-symbol/GOLD.SG/overrides", json={field: value}
    )
    patched = real_client.patch(
        _details_path(real_client), json={field: {"value": value}}
    )

    assert replaced.status_code == patched.status_code == 422
    assert replaced.json() == patched.json()
    assert replaced.json()["code"] == code


def test_ein_langer_text_kommt_ueber_jeden_weg_zurueck(real_client: TestClient) -> None:
    """Der Leseweg hatte eine engere Grenze als der Schreibweg und brach ab (T-187)."""
    longest = "x" * TEXT_MAX_LENGTH
    patched = real_client.patch(
        _details_path(real_client), json={"provider": {"value": longest}}
    )
    assert patched.status_code == 200, patched.text

    fetched = real_client.get("/instruments/by-symbol/GOLD.SG/overrides")

    assert fetched.status_code == 200
    assert fetched.json()["provider"] == longest


def test_endpoint_weist_einen_falschen_typ_ab(client: TestClient) -> None:
    response = client.put(
        "/instruments/by-symbol/GOLD.SG/overrides", json={"ter": "viel"}
    )

    assert response.status_code == 422


def test_endpoint_meldet_unbekanntes_symbol(client: TestClient) -> None:
    assert (
        client.put("/instruments/by-symbol/XXX/overrides", json={}).status_code == 404
    )
    assert client.get("/instruments/by-symbol/XXX/overrides").status_code == 404


# ─── Die Antwort des Kurs-Endpoints ──────────────────────────────────────────


class _LiveSource:
    """Live-Beschaffung als Attrappe.

    Ohne Antwort im Gepäck ist jeder Zugriff ein Fehler — so fällt auf, wenn ein
    Test versehentlich den Live-Pfad nimmt statt des Caches.
    """

    def __init__(
        self, response: QuoteResponse | None = None, unavailable: bool = False
    ) -> None:
        self._response = response
        self._unavailable = unavailable

    def _deliver(self, identifier: str) -> QuoteResponse:
        if self._unavailable:
            raise QuoteUnavailableError(identifier)
        if self._response is None:
            raise AssertionError(f"unerwartet live beschafft: {identifier}")
        return self._response.model_copy(deep=True)

    def get_quote_by_isin(self, isin: str, enrich_etf: bool = True) -> QuoteResponse:
        return self._deliver(isin)

    def get_quote_by_symbol(
        self, symbol: str, enrich_etf: bool = True
    ) -> QuoteResponse:
        return self._deliver(symbol)

    def get_quote_for_known(
        self,
        symbol: str,
        isin: str | None = None,
        exchange: str | None = None,
        instrument_type: str | None = None,
        identity: object | None = None,
        enrich_etf: bool = True,
        name: str | None = None,
    ) -> QuoteResponse:
        return self._deliver(isin or symbol)


class _SilentSync:
    """EOD-Sync, der nichts nachzieht — die Volatilität bleibt damit leer."""

    def sync(
        self,
        instrument_id: int,
        symbol: str,
        start: str,
        *,
        identity: object | None = None,
        instrument_type: str | None = None,
    ) -> None:
        return None


def _service(
    repo: QuoteRepository,
    source: _LiveSource | None = None,
    *,
    ttl_hours: int = 24 * 365,
) -> CachedQuoteService:
    """Cache-Dienst auf einem echten Repository.

    Die Vorgabe-TTL ist absichtlich riesig: Ein gespeicherter Kurs gilt damit
    als frisch, und der Test nimmt den Cache-Pfad. Wer den Live-Pfad prüfen
    will, setzt `ttl_hours=0`.
    """
    return CachedQuoteService(
        quote_service=source or _LiveSource(),  # type: ignore[arg-type]
        repository=repo,
        ttl_hours=ttl_hours,
        daily_sync=_SilentSync(),  # type: ignore[arg-type]
    )


def test_der_kurs_endpoint_kennt_die_manuellen_werte(repo: QuoteRepository) -> None:
    """Der eigentliche Bug: Die Regel galt nur in der Liste, nicht im Kurs.

    `apply_overrides` lief ausschließlich in `list_instruments`. Wer dieselbe
    Kennzahl über `/quote` abfragte — die Oberfläche im JSON-Fenster, Excel
    über Power Query, jedes Skript — bekam den rohen Wert der Quelle und damit
    ein „nicht gesetzt", obwohl etwas eingetragen war.
    """
    instrument_id = repo.save_quote(_quote(accumulating=None, ter=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"ter": 0.12, "accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    response = _service(repo).get_by_isin("DE000EWG0LD1")

    assert response.accumulating is True
    assert response.ter == 0.12


def test_der_kurs_endpoint_laesst_der_quelle_den_vortritt(
    repo: QuoteRepository,
) -> None:
    """Dieselbe Vorrang-Regel wie in der Liste — nicht eine zweite daneben."""
    instrument_id = repo.save_quote(_quote(accumulating=True, ter=0.20)).instrument_id
    repo.set_overrides(
        instrument_id, {"ter": 0.99, "accumulating": False}, "2026-08-17T10:00:00+00:00"
    )

    response = _service(repo).get_by_isin("DE000EWG0LD1")

    assert response.ter == 0.20
    assert response.accumulating is True


def test_der_kurs_endpoint_ohne_eintrag_bleibt_unveraendert(
    repo: QuoteRepository,
) -> None:
    # Ohne Eintrag darf nichts passieren — auch keine leere Zeile dazuerfinden.
    repo.save_quote(_quote(accumulating=None, ter=None))

    response = _service(repo).get_by_isin("DE000EWG0LD1")

    assert response.accumulating is None
    assert response.ter is None


def test_der_kurs_endpoint_kennt_sie_auch_per_symbol(repo: QuoteRepository) -> None:
    """Papiere ohne ISIN gehen über `/quote?symbol=` — derselbe Anspruch."""
    instrument_id = repo.save_quote(_quote(accumulating=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    assert _service(repo).get_by_symbol("GOLD.SG").accumulating is True


def test_ein_frisch_beschaffter_kurs_kennt_sie_ebenfalls(repo: QuoteRepository) -> None:
    """Der Live-Pfad baut die Antwort aus der Quelle, nicht aus der Zeile.

    Ohne die Regel an dieser Stelle hinge es am Zufall der TTL, ob eine
    Abfrage den eingetragenen Wert zeigt oder nicht.
    """
    instrument_id = repo.save_quote(_quote(accumulating=None, ter=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"ter": 0.30, "accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    # TTL 0 ⇒ der gespeicherte Kurs gilt als alt, die Quelle wird gefragt.
    service = _service(
        repo, _LiveSource(_quote(accumulating=None, ter=None)), ttl_hours=0
    )
    response = service.get_by_isin("DE000EWG0LD1")

    assert response.accumulating is True
    assert response.ter == 0.30


def test_auch_ein_veralteter_kurs_kennt_sie(repo: QuoteRepository) -> None:
    """Fällt die Quelle aus, kommt der alte Wert — mit den Eingaben darauf."""
    instrument_id = repo.save_quote(_quote(accumulating=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    service = _service(repo, _LiveSource(unavailable=True), ttl_hours=0)
    response = service.get_by_isin("DE000EWG0LD1")

    assert response.stale is True
    assert response.accumulating is True


def test_refresh_liefert_sie_mit_zurueck(repo: QuoteRepository) -> None:
    """`POST /refresh/{isin}` gibt die neue Antwort direkt an die Oberfläche."""
    instrument_id = repo.save_quote(_quote(accumulating=None, ter=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"ter": 0.30, "accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    service = _service(repo, _LiveSource(_quote(accumulating=None, ter=None)))
    response = service.refresh_one("DE000EWG0LD1")

    assert response.accumulating is True
    assert response.ter == 0.30


def test_refresh_per_symbol_liefert_sie_ebenfalls(repo: QuoteRepository) -> None:
    instrument_id = repo.save_quote(_quote(accumulating=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    service = _service(repo, _LiveSource(_quote(accumulating=None)))

    assert service.refresh_one_by_symbol("GOLD.SG").accumulating is True


def test_der_refresh_schreibt_den_manuellen_wert_nicht_in_die_zeile(
    repo: QuoteRepository,
) -> None:
    """Die Antwort trägt ihn, die Instrumentenzeile nicht.

    Sonst wäre die Trennung der Tabellen wieder hinfällig: Der nächste Lauf der
    Quelle fände einen Wert vor, den er nicht gesetzt hat, und die Eingabe
    ließe sich nie wieder von der Quelle unterscheiden.
    """
    instrument_id = repo.save_quote(_quote(accumulating=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    _service(repo, _LiveSource(_quote(accumulating=None))).refresh_one("DE000EWG0LD1")

    row = repo.get_instrument_by_isin("DE000EWG0LD1")
    assert row is not None
    assert row["accumulating"] is None


def test_jede_kennzahl_tragende_antwort_kennt_die_regel() -> None:
    """Wächter über die Fläche, nicht über einen einzelnen Pfad.

    Der Bug war nicht, dass eine Stelle falsch rechnete — sondern dass es eine
    zweite Stelle überhaupt gab. Wächst ein Modell mit `ter`, `volatility` oder
    `accumulating` dazu, muss jemand entscheiden, wo die Regel dort greift;
    dieser Test zwingt die Entscheidung, statt sie zu vergessen.
    """
    import inspect

    from pydantic import BaseModel

    from app import models

    carrying = {
        name
        for name, obj in vars(models).items()
        if inspect.isclass(obj)
        and issubclass(obj, BaseModel)
        and obj is not BaseModel
        and set(OVERRIDE_FIELDS) & set(obj.model_fields)
    }

    assert carrying == {
        "QuoteResponse",  # /quote, /quote/{isin}, /refresh/… — über _with_overrides
        "InstrumentSummary",  # /instruments — über apply_overrides
        "InstrumentOverrides",  # die Eingaben selbst, absichtlich roh
    }


def test_das_eingabemodell_deckt_genau_die_override_felder() -> None:
    """`InstrumentOverrides` und `OVERRIDE_FIELDS` müssen deckungsgleich sein.

    Der Endpoint schreibt bei jedem Aufruf den **vollständigen** Satz, und
    `repository.set_overrides` siebt dabei nach `OVERRIDE_FIELDS`. Ein neuntes
    Feld nur am Modell käme also durch die Validierung und würde beim Schreiben
    stillschweigend weggeworfen — der Aufruf meldet Erfolg, der Wert ist weg.
    Umgekehrt ließe sich ein Feld nur in `OVERRIDE_FIELDS` über den Endpoint
    nie befüllen, weil das Eingabemodell es gar nicht annimmt.

    Beide Fehler laufen ohne Ausnahme durch; nur dieser Vergleich zeigt sie.
    """
    assert set(OVERRIDE_FIELDS) == set(InstrumentOverrides.model_fields)


def test_die_liste_des_dienstes_wendet_die_regel_an(repo: QuoteRepository) -> None:
    """`/instruments` — der eine Pfad, der die Regel schon vorher hatte.

    Geprüft wurden bisher Repository und Regel getrennt; dass der Dienst beide
    verbindet, stand nur im Code. Damit fiele ein entfernter Aufruf niemandem
    auf.
    """
    instrument_id = repo.save_quote(_quote(accumulating=None, ter=None)).instrument_id
    repo.set_overrides(
        instrument_id, {"ter": 0.30, "accumulating": True}, "2026-08-17T10:00:00+00:00"
    )

    row = next(
        entry
        for entry in _service(repo).list_instruments()
        if entry["id"] == instrument_id
    )

    assert row["accumulating"] is True
    assert row["ter"] == 0.30
    assert row["manual_fields"] == ["ter", "accumulating"]


def test_die_ter_grenze_laesst_reale_werte_durch(client: TestClient) -> None:
    """5 % ist die Grenze, nicht das Verbot.

    Der Wert fängt Vertipper ab (50 statt 0,50) und lässt jeden handelbaren
    Fall zu: ETFs liegen bei 0,03–1 %, aktive Fonds bis rund 3 %.
    """
    response = client.put("/instruments/by-symbol/GOLD.SG/overrides", json={"ter": 5})

    assert response.status_code == 200
    assert response.json()["ter"] == 5


def test_die_neuen_felder_kommen_durch_die_validierung(client: TestClient) -> None:
    """Der Grund, Spalten statt einer generischen Tabelle zu nehmen.

    Geprüft wird hier **nur** die Annahme: Ein gültiger Satz darf nicht an der
    Validierung scheitern. Dass die Werte auch zurückkommen, kann dieser Task
    noch nicht halten — Dienst und Endpoint reichen sie erst ab Task 4 durch.
    Der Rundlauf wird dort geprüft.
    """
    response = client.put(
        "/instruments/by-symbol/GOLD.SG/overrides",
        json={"fund_size": 129445.0, "fund_currency": "USD", "fund_domicile": "Irland"},
    )

    assert response.status_code == 200


def test_endpoint_schreibt_und_liest_alle_acht(client: TestClient) -> None:
    response = client.put(
        "/instruments/by-symbol/GOLD.SG/overrides",
        json={"provider": "iShares", "fund_domicile": "Irland", "ter": 0.25},
    )

    assert response.status_code == 200
    fetched = client.get("/instruments/by-symbol/GOLD.SG/overrides").json()
    assert fetched["provider"] == "iShares"
    assert fetched["fund_domicile"] == "Irland"
    assert fetched["ter"] == 0.25


def test_der_rundlauf_traegt_auch_die_fondswaehrung(client: TestClient) -> None:
    """Aus Task 2 hierher gezogen: Erst hier reicht der Endpoint sie durch."""
    client.put(
        "/instruments/by-symbol/GOLD.SG/overrides",
        json={"fund_size": 129445.0, "fund_currency": "USD", "fund_domicile": "Irland"},
    )

    fetched = client.get("/instruments/by-symbol/GOLD.SG/overrides").json()

    assert fetched["fund_currency"] == "USD"
    assert fetched["fund_size"] == 129445.0


# ─── Der echte Dienst ────────────────────────────────────────────────────────
#
# Alle Endpoint-Tests oben laufen über `_FakeService` — der Router bekommt
# damit nie den echten `CachedQuoteService` zu Gesicht. Ohne diesen Test bliebe
# unentdeckt, ob `CachedQuoteService.set_overrides` überhaupt zu der Signatur
# passt, die `repository.set_overrides` seit Task 3 verlangt.


def test_der_echte_dienst_schreibt_und_liest_alle_acht_felder(
    repo: QuoteRepository,
) -> None:
    """Rundlauf ohne Attrappe: echter Dienst, echtes Repository, temporäre DB."""
    repo.save_quote(_quote())
    values = {
        "ter": 0.25,
        "volatility": 30.0,
        "accumulating": True,
        "provider": "iShares",
        "replication": "Physical",
        "fund_size": 129445.0,
        "fund_domicile": "Irland",
        "fund_currency": "USD",
    }

    written = _service(repo).set_overrides("GOLD.SG", values)
    fetched = _service(repo).get_overrides("GOLD.SG")

    assert written == values
    assert fetched == values


def test_der_echte_dienst_meldet_unbekanntes_symbol(repo: QuoteRepository) -> None:
    with pytest.raises(InstrumentNotFoundError):
        _service(repo).set_overrides("UNBEKANNT", {"ter": 0.25})
