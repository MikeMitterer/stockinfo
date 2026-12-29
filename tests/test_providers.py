"""Tests der Provider-Parsing-Logik (externe Aufrufe gemockt, kein Netz)."""

import httpx
import pytest
import structlog

import app.providers.justetf_provider as justetf_module
import app.providers.yfinance_etf_provider as yfinance_etf_module
import app.providers.yfinance_provider as yfinance_module
from app.providers.base import EtfDetails
from app.providers.composite_etf import CompositeEtfEnricher
from app.providers.justetf_provider import JustEtfProvider
from app.providers.openfigi_provider import OpenFigiClient
from app.providers.yfinance_etf_provider import YFinanceEtfEnricher
from app.providers.yfinance_provider import YFinanceProvider

# ─── OpenFIGI ─────────────────────────────────────────────────────────────────


def test_openfigi_ohne_treffer() -> None:
    assert OpenFigiClient._extract_match([{"warning": "No identifier found."}]) is None
    assert OpenFigiClient._extract_match([]) is None
    assert OpenFigiClient._extract_match({}) is None


@pytest.mark.parametrize(("key", "expected"), [("mein-schluessel", "mein-schluessel"), ("", None)])
def test_openfigi_schickt_einen_gesetzten_schluessel_mit(monkeypatch, key, expected) -> None:
    """Ohne den Header gälte das anonyme Ratenlimit, und niemand sähe, warum."""
    sent: list[httpx.Headers] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request.headers)
        return httpx.Response(200, json=[{"warning": "No identifier found."}])

    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        monkeypatch.setattr("app.providers.openfigi_provider.httpx.post", client.post)
        OpenFigiClient(api_key=key).map_isin("IE00B4L5Y983", "XETR")

    assert [headers.get("X-OPENFIGI-APIKEY") for headers in sent] == [expected]


def test_zustaendigkeit_ohne_isin_haengt_an_boerse_und_waehrung() -> None:
    """Ohne ISIN muss die Zuständigkeit trotzdem beantwortbar sein.

    Für `XIC.TO` nennt yfinance keine ISIN. Bisher griff dann der
    konservative Pfad, und der Anbieter blieb leer — obwohl `.TO` in CAD
    ersichtlich nicht europäisch ist und justETF dieses Papier gar nicht
    führt. Die Frage „führt diese Quelle das Papier?" braucht die ISIN nicht,
    wenn Börse und Währung sie schon beantworten.
    """
    justetf = JustEtfProvider()
    yahoo = YFinanceEtfEnricher()

    assert justetf.is_responsible(None, exchange="Toronto", currency="CAD") is False
    assert yahoo.is_responsible(None, exchange="Toronto", currency="CAD") is True

    assert justetf.is_responsible(None, exchange="Xetra", currency="EUR") is True
    assert yahoo.is_responsible(None, exchange="Xetra", currency="EUR") is False


def test_zustaendigkeit_ohne_jeden_hinweis_bleibt_konservativ() -> None:
    """Weder ISIN noch Börse noch Währung: dann weiß niemand etwas.

    Der Schutz des gespeicherten Standes gewinnt im Zweifel — ein
    europäischer ETF, dessen ISIN gerade fehlt, darf seine Kennzahlen nicht
    verlieren.
    """
    assert JustEtfProvider().is_responsible(None) is False
    assert YFinanceEtfEnricher().is_responsible(None) is False


def test_die_isin_schlaegt_boerse_und_waehrung() -> None:
    """Ist die ISIN da, entscheidet sie — sie ist die genauere Angabe.

    Ein irischer UCITS-ETF an der Londoner Börse in GBp bleibt ein Fall für
    justETF, auch wenn die Börse nach etwas anderem aussieht.
    """
    assert (
        JustEtfProvider().is_responsible(
            "IE00B4L5Y983", exchange="London LSE", currency="GBp"
        )
        is True
    )
    assert (
        JustEtfProvider().is_responsible(
            "US9229087690", exchange="Xetra", currency="EUR"
        )
        is False
    )


def test_openfigi_verwirft_einen_bloomberg_bezeichner() -> None:
    """Ein FIGI-Ticker ist nicht immer ein Symbol.

    Gemessen am 2026-08-21: `CA78012H5675` (Vorzugsaktie der Royal Bank) liefert
    an `XTSE` genau einen Treffer, `RY V3.65 PERP BB`. Mit Börsensuffix wird
    daraus `RY V3.65 PERP BB.TO`, und yfinance antwortet 404. Weil OpenFIGI
    „getroffen" hatte, kam der Yahoo-Fallback nie an die Reihe.
    """
    data = [{"data": [{"ticker": "RY V3.65 PERP BB", "exchCode": "TORONTO"}]}]
    assert OpenFigiClient._extract_match(data) is None


def test_openfigi_behaelt_uebliche_symbolzeichen() -> None:
    """Punkt, Bindestrich und Ziffern kommen in echten Symbolen vor.

    `BRK-B` (US), `RY.PR.J` (Toronto), `7203` (Tokio) — der Filter darf nur
    aussortieren, was als Yahoo-Symbol nicht taugt.
    """
    for ticker in ("BRK-B", "RY.PR.J", "7203", "VGWL"):
        data = [{"data": [{"ticker": ticker}]}]
        match = OpenFigiClient._extract_match(data)
        assert match is not None and match.ticker == ticker


# ─── justETF ──────────────────────────────────────────────────────────────────


def test_justetf_mappt_dict_felder(monkeypatch) -> None:
    overview = {
        "name": "Vanguard FTSE All-World",
        "ter": 0.19,
        "fund_provider": "Vanguard",
        "replication": "Physical(Optimized sampling)",
        "fund_size_eur": 22638.0,
        "fund_currency": "USD",
        "volatility_1y": 9.95,
        "distribution_policy": "Distributing",
    }
    monkeypatch.setattr(
        justetf_module.justetf_scraping, "get_etf_overview", lambda isin, **kw: overview
    )

    details = JustEtfProvider().fetch_etf("IE00B3RBWM25")

    assert details is not None
    assert details.ter == 0.19
    assert details.provider == "Vanguard"
    assert details.volatility == 9.95
    assert details.accumulating is False


def test_justetf_fondsgroesse_bleibt_in_millionen(monkeypatch) -> None:
    """justETF schreibt „EUR 22,638 m"; die Bibliothek liefert daraus 22638.0.

    Der Katalog führt die Fondsgröße in Mio. EUR, der Wert bleibt also
    unverändert. Die Einheit deklariert das justETF-Plugin.
    """
    overview = {"fund_size_eur": 22638.0}
    monkeypatch.setattr(
        justetf_module.justetf_scraping, "get_etf_overview", lambda isin, **kw: overview
    )

    details = JustEtfProvider().fetch_etf("IE00B3RBWM25")

    assert details is not None
    assert details.fund_size == 22638.0


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Physical(Optimized sampling)", "Physical (Optimized sampling)"),
        ("Physical (Full replication)", "Physical (Full replication)"),
        ("Synthetic", "Synthetic"),
    ],
    ids=["leerzeichen-fehlt", "leerzeichen-vorhanden", "ohne-klammer"],
)
def test_justetf_replikation_hat_leerzeichen_vor_der_klammer(monkeypatch, raw, expected) -> None:
    overview = {"replication": raw}
    monkeypatch.setattr(
        justetf_module.justetf_scraping, "get_etf_overview", lambda isin, **kw: overview
    )

    details = JustEtfProvider().fetch_etf("IE00B3RBWM25")

    assert details is not None
    assert details.replication == expected


def test_justetf_thesaurierend_wird_erkannt(monkeypatch) -> None:
    overview = {"name": "iShares Core MSCI World", "distribution_policy": "Accumulating"}
    monkeypatch.setattr(
        justetf_module.justetf_scraping, "get_etf_overview", lambda isin, **kw: overview
    )

    details = JustEtfProvider().fetch_etf("IE00B4L5Y983")

    assert details is not None
    assert details.accumulating is True


def test_justetf_fehler_gibt_none(monkeypatch) -> None:
    def boom(isin: str, **kw: object) -> dict:
        raise RuntimeError("scrape failed")

    monkeypatch.setattr(justetf_module.justetf_scraping, "get_etf_overview", boom)
    assert JustEtfProvider().fetch_etf("IE00B3RBWM25") is None


def test_justetf_ohne_kennzahlen_gilt_als_keine_antwort(monkeypatch) -> None:
    """Seite geladen, aber keine Kennzahl gelesen: Das ist kein Messwert.

    So sah die Antwort aus, als justETF die Stammdaten in eine andere Tabelle
    verschob: Name, Bestände und Länder kamen, TER und Fondsgröße nicht, und
    `currency_hedged` stand falsch auf ``True``. Als Antwort gewertet, hätte sie
    den gespeicherten Stand mit lauter leeren Werten überschrieben.
    """
    overview = {
        "isin": "IE00B4L5Y983",
        "name": "iShares Core MSCI World UCITS ETF USD (Acc)",
        "ter": None,
        "fund_size_eur": None,
        "fund_provider": None,
        "currency_hedged": True,
        "top_holdings": [{"name": "NVIDIA Corp.", "percentage": 5.53, "isin": None}],
    }
    monkeypatch.setattr(
        justetf_module.justetf_scraping, "get_etf_overview", lambda isin, **kw: overview
    )

    assert JustEtfProvider().fetch_etf("IE00B4L5Y983") is None


def test_justetf_liefert_domizil_und_fondswaehrung(monkeypatch) -> None:
    overview = {
        "name": "iShares Core MSCI World",
        "fund_domicile": "Ireland",
        "fund_currency": "USD",
    }
    monkeypatch.setattr(
        justetf_module.justetf_scraping, "get_etf_overview", lambda isin, **kw: overview
    )

    details = JustEtfProvider().fetch_etf("IE00B4L5Y983")

    assert details is not None
    assert details.fund_domicile == "Ireland"
    assert details.fund_currency == "USD"


def test_justetf_ueberspringt_nicht_europaeische_isin(monkeypatch) -> None:
    """US-/nicht-europäische ISINs werden gar nicht erst gescraped."""
    calls: list[str] = []

    def spy(isin: str, **kw: object) -> dict:
        calls.append(isin)
        return {"name": "sollte nicht passieren"}

    monkeypatch.setattr(justetf_module.justetf_scraping, "get_etf_overview", spy)

    assert JustEtfProvider().fetch_etf("US78462F1030") is None  # SPY (US)
    assert calls == []  # kein Scrape-Aufruf


def test_justetf_versucht_europaeische_isin(monkeypatch) -> None:
    """Europäische UCITS-ISIN (IE/LU/…) wird gescraped."""
    calls: list[str] = []

    def overview(isin: str, **kw: object) -> dict:
        calls.append(isin)
        return {"name": "iShares", "ter": 0.2}

    monkeypatch.setattr(justetf_module.justetf_scraping, "get_etf_overview", overview)

    details = JustEtfProvider().fetch_etf("IE00B4L5Y983")
    assert details is not None
    assert calls == ["IE00B4L5Y983"]


def test_is_european_isin() -> None:
    from app.providers.justetf_provider import is_european_isin

    assert is_european_isin("IE00B4L5Y983") is True
    assert is_european_isin("LU0274208692") is True
    assert is_european_isin("ie00b4l5y983") is True  # case-insensitive
    assert is_european_isin("US78462F1030") is False
    assert is_european_isin("CA0679011084") is False
    assert is_european_isin("") is False


# ─── yfinance ─────────────────────────────────────────────────────────────────


class FakeFastInfo:
    """Imitiert yfinance FastInfo (nur Attribut-Zugriff)."""

    last_price = 160.98
    currency = "EUR"
    exchange = "GER"
    last_volume = 14403
    quote_type = "ETF"


class FakeTicker:
    """Imitiert yfinance Ticker."""

    fast_info = FakeFastInfo()
    isin = "IE00B3RBWM25"

    def get_info(self) -> dict:
        return {"longName": "Vanguard FTSE All-World UCITS ETF"}


def test_yfinance_fetch_quote(monkeypatch) -> None:
    monkeypatch.setattr(yfinance_module.yf, "Ticker", lambda symbol: FakeTicker())

    quote = YFinanceProvider().fetch_quote("VGWL.DE")

    assert quote is not None
    assert quote.price == 160.98
    assert quote.currency == "EUR"
    assert quote.type == "etf"
    assert quote.volume == 14403
    assert quote.name == "Vanguard FTSE All-World UCITS ETF"
    assert quote.isin == "IE00B3RBWM25"


def test_yfinance_ein_unwandelbar_grosser_wert_gibt_none() -> None:
    """**Dritte Fundstelle des Befunds aus T-27a Runde 3.**

    `float(10**10000)` wirft `OverflowError`, und der stand nicht in der
    aufgefangenen Liste — ein solcher Rohwert hätte den ganzen Abruf beendet,
    statt den Weg jedes anderen unbrauchbaren Werts zu nehmen. Fachlich ist er
    kein Kurs; die Antwort darauf heißt `None` und damit Cache-Rückfall.
    """
    assert YFinanceProvider()._as_tradeable_price(10**10000) is None
    assert YFinanceProvider()._as_tradeable_price(141.55) == 141.55


def test_yfinance_protokolliert_den_verworfenen_rohwert(monkeypatch) -> None:
    """Sonst steht im Log immer `None`, und niemand sieht, was Yahoo geliefert hat."""
    monkeypatch.setattr(yfinance_module.yf, "Ticker", lambda symbol: _FakeTicker(price=-1.5))

    with structlog.testing.capture_logs() as logs:
        YFinanceProvider().fetch_quote("VGWL.DE")

    assert [entry["raw"] for entry in logs if entry["event"] == "fetch_quote_no_price"] == ["-1.5"]


def test_yfinance_ohne_preis_gibt_none(monkeypatch) -> None:
    class NoPrice(FakeTicker):
        fast_info = type("F", (), {"last_price": None})()

    monkeypatch.setattr(yfinance_module.yf, "Ticker", lambda symbol: NoPrice())
    assert YFinanceProvider().fetch_quote("VGWL.DE") is None


def test_yfinance_helfer() -> None:
    provider = YFinanceProvider()
    assert provider._as_int("42") == 42
    assert provider._as_int(None) is None
    assert provider._as_int("x") is None
    assert provider._quote_time({"regularMarketTime": 0}).startswith("1970-01-01")
    assert provider._safe_isin(FakeTicker()) == "IE00B3RBWM25"


def test_yfinance_fetch_fx_rate(monkeypatch) -> None:
    class _FxFast:
        last_price = 1.1538

    class _FxTicker:
        fast_info = _FxFast()

    captured = {}

    def fake_ticker(symbol):
        captured["symbol"] = symbol
        return _FxTicker()

    monkeypatch.setattr(yfinance_module.yf, "Ticker", fake_ticker)

    answer = YFinanceProvider().fetch_fx_rate("EUR", "USD")

    assert answer.value == 1.1538
    assert captured["symbol"] == "EURUSD=X"


def test_yfinance_ohne_kurs_meldet_keine_stoerung(monkeypatch) -> None:
    """Yahoo hat geantwortet und führt das Paar nicht — **kein Ausfall**.

    Der Unterschied trägt bis in den Statuscode: Ohne ihn beantwortet die App
    ein nicht geführtes Paar mit `502` und schickt den Betreiber zur
    Fehlersuche bei seiner Quelle.
    """
    class _NoRate:
        fast_info = type("F", (), {"last_price": None})()

    monkeypatch.setattr(yfinance_module.yf, "Ticker", lambda s: _NoRate())

    answer = YFinanceProvider().fetch_fx_rate("EUR", "USD")

    assert answer.is_hit is False
    assert answer.disturbed is False


def test_ein_geworfener_abruf_ist_eine_stoerung(monkeypatch) -> None:
    """Die Gegenprobe: Wirft der Abruf, war die Quelle wirklich gestört."""
    def _boom(symbol: str):
        raise RuntimeError("Netz weg")

    monkeypatch.setattr(yfinance_module.yf, "Ticker", _boom)

    answer = YFinanceProvider().fetch_fx_rate("EUR", "USD")

    assert answer.is_hit is False
    assert answer.disturbed is True


def test_unbekannte_ausschuettungspolitik_bleibt_unbekannt(monkeypatch) -> None:
    """Was justETF nicht als bekannt meldet, darf keine Aussage werden.

    Die Regel lautete „beginnt mit accumul → thesaurierend, sonst
    ausschüttend". Damit wurde jeder neue oder unerwartete Providerwert — eine
    Umbenennung, eine Übersetzung, ein leeres Feld mit Leerzeichen — als
    belastbares „ausschüttend" gespeichert. Die Dokumentation der Methode
    versprach an dieser Stelle bereits `None`; nur der Code hielt sich nicht
    daran.

    `None` heißt „nicht gepflegt" und lässt sich von Hand nachtragen; ein
    falsches `False` sieht wie eine gesicherte Angabe aus.
    """
    for policy in ("Thesaurierend", "unbekannt", "n/a", "Acc.", "-", "   "):
        # Mit einer Kennzahl daneben: Eine Übersicht ganz ohne Kennzahl gilt
        # nicht als Antwort (`test_justetf_ohne_kennzahlen_gilt_als_keine_antwort`).
        monkeypatch.setattr(
            justetf_module.justetf_scraping,
            "get_etf_overview",
            lambda isin, **kw: {"distribution_policy": policy, "ter": 0.2},
        )

        details = JustEtfProvider().fetch_etf("IE00B3RBWM25")

        assert details is not None
        assert details.accumulating is None, f"'{policy}' ist keine Aussage"


def test_bekannte_ausschuettungspolitik_wird_unabhaengig_von_schreibweise_erkannt(
    monkeypatch,
) -> None:
    """Gross-/Kleinschreibung und Leerraum sind Formatierung, keine Bedeutung."""
    cases = {
        "Accumulating": True,
        "accumulating": True,
        "  ACCUMULATING ": True,
        "Distributing": False,
        "distributing": False,
        "  DISTRIBUTING ": False,
    }
    for policy, expected_accumulating in cases.items():
        monkeypatch.setattr(
            justetf_module.justetf_scraping,
            "get_etf_overview",
            lambda isin, **kw: {"distribution_policy": policy},
        )

        details = JustEtfProvider().fetch_etf("IE00B3RBWM25")

        assert details is not None
        assert details.accumulating is expected_accumulating, policy


class _FakeTicker(FakeTicker):
    """Wie `FakeTicker`, nur mit frei wählbarem Kurs."""

    def __init__(self, price: float) -> None:
        self.fast_info = type(
            "F", (), {"last_price": price, "currency": "EUR", "last_volume": 1,
                      "exchange": "GER", "quote_type": "ETF"}
        )()


@pytest.mark.parametrize("broken", [float("nan"), float("inf"), float("-inf"), 0.0, -1.5])
def test_unbrauchbare_kurse_werden_verworfen(monkeypatch, broken) -> None:
    """Nicht jeder Zahlenwert ist ein Kurs.

    Geprüft wurde bisher nur gegen `None`. `NaN` und `Infinity` überstehen
    Pydantic als float, landen in SQLite und brechen spätestens bei strikter
    JSON-Serialisierung mit einem 500. Ein Kurs von 0 oder darunter ist
    fachlich ebenso wenig ein Kurs — er würde Renditen und Volatilität
    verfälschen, statt sie als fehlend auszuweisen.
    """
    monkeypatch.setattr(
        yfinance_module.yf, "Ticker", lambda symbol: _FakeTicker(price=broken)
    )

    assert YFinanceProvider().fetch_quote("VGWL.DE") is None


@pytest.mark.parametrize("broken", [float("nan"), float("inf"), 0.0, -1.0])
def test_unbrauchbare_wechselkurse_werden_verworfen(monkeypatch, broken) -> None:
    monkeypatch.setattr(
        yfinance_module.yf, "Ticker", lambda symbol: _FakeTicker(price=broken)
    )

    assert YFinanceProvider().fetch_fx_rate("EUR", "USD").is_hit is False


def test_brauchbarer_kurs_kommt_durch(monkeypatch) -> None:
    """Die Gegenrichtung — sonst wäre die Prüfung ein stiller Totalausfall."""
    monkeypatch.setattr(
        yfinance_module.yf, "Ticker", lambda symbol: _FakeTicker(price=160.98)
    )

    quote = YFinanceProvider().fetch_quote("VGWL.DE")

    assert quote is not None
    assert quote.price == 160.98
    assert YFinanceProvider().fetch_fx_rate("EUR", "USD").value == 160.98


# ─── yfinance als ETF-Quelle (nicht-europäische Papiere) ──────────────────────


class _FakeFundsTicker:
    """Ersetzt ``yf.Ticker`` für den ETF-Enricher."""

    def __init__(self, family: str | None = "Vanguard", boom: bool = False) -> None:
        self._family = family
        self._boom = boom

    @property
    def info(self) -> dict:
        if self._boom:
            raise RuntimeError("Yahoo antwortet nicht")
        return {"fundFamily": self._family, "quoteType": "ETF", "currency": "USD"}


def test_yfinance_etf_ist_fuer_europaeische_isins_nicht_zustaendig() -> None:
    """Dort führt justETF das Papier — zwei Quellen für dasselbe Feld wären eine zu viel."""
    enricher = YFinanceEtfEnricher()

    assert enricher.is_responsible("IE00B4L5Y983") is False
    assert enricher.is_responsible("DE0007164600") is False


def test_yfinance_etf_ist_fuer_us_und_kanada_zustaendig() -> None:
    enricher = YFinanceEtfEnricher()

    assert enricher.is_responsible("US9229087690") is True
    assert enricher.is_responsible("CA46434V6817") is True


def test_yfinance_etf_liefert_den_anbieter(monkeypatch) -> None:
    """Der Anbieter kommt verlässlich — mehr wird bewusst nicht übernommen.

    `ter` und `fund_size` bleiben leer: yfinance nennt die Kostenquote je nach
    Feld als Prozent (0.03) oder als Anteil (0.0003), und das Fondsvolumen in
    Landeswährung, während das Modell Mio. EUR erwartet. Ein falscher Wert wäre
    hier schlimmer als keiner — er verdeckt einen von Hand nachgetragenen,
    statt die Lücke offen zu lassen (siehe `apply_overrides`).
    """
    monkeypatch.setattr(
        yfinance_etf_module.yf, "Ticker", lambda symbol: _FakeFundsTicker("Vanguard")
    )

    details = YFinanceEtfEnricher().fetch_etf("US9229087690", symbol="VTI")

    assert details is not None
    assert details.provider == "Vanguard"
    assert details.ter is None
    assert details.fund_size is None
    assert details.source == "yfinance"


def test_yfinance_etf_ohne_anbieter_ist_trotzdem_eine_antwort(monkeypatch) -> None:
    """„Abgefragt, nichts gefunden" ist eine Aussage — „nicht erreichbar" nicht.

    Nur der Unterschied zwischen beiden entscheidet, ob `metadata_complete`
    trägt. Käme hier ``None`` zurück, bliebe ein US-ETF ohne Anbieterangabe
    dauerhaft unvollständig und damit ohne `source`.
    """
    monkeypatch.setattr(
        yfinance_etf_module.yf, "Ticker", lambda symbol: _FakeFundsTicker(None)
    )

    details = YFinanceEtfEnricher().fetch_etf("US9229087690", symbol="VTI")

    assert details is not None
    assert details.provider is None


def test_yfinance_etf_fehler_liefert_none(monkeypatch) -> None:
    monkeypatch.setattr(
        yfinance_etf_module.yf, "Ticker", lambda symbol: _FakeFundsTicker(boom=True)
    )

    assert YFinanceEtfEnricher().fetch_etf("US9229087690", symbol="VTI") is None


def test_yfinance_etf_ohne_symbol_liefert_nichts(monkeypatch) -> None:
    """Yahoo kennt keine ISINs — ohne Symbol ist nichts abzufragen."""
    monkeypatch.setattr(
        yfinance_etf_module.yf, "Ticker", lambda symbol: _FakeFundsTicker("Vanguard")
    )

    assert YFinanceEtfEnricher().fetch_etf("US9229087690") is None


# ─── Zusammenspiel der ETF-Quellen ────────────────────────────────────────────


class _ContextDependentEnricher:
    """Liefert nur, wenn er beim **Abruf** Börse und Währung bekommt.

    Bildet ab, was das Protokoll zusagt: `fetch_etf` nimmt denselben Kontext
    entgegen wie `is_responsible`. Die beiden heutigen Quellen brauchen ihn
    beim Abruf zufällig nicht — Yahoo arbeitet über das Symbol, justETF über
    die ISIN. Eine dritte Quelle (T-23) darf sich darauf verlassen.
    """

    def __init__(self) -> None:
        self.fetch_context: tuple | None = None

    def is_responsible(
        self,
        isin: str | None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> bool:
        return currency == "CAD"

    def fetch_etf(
        self,
        isin: str | None,
        symbol: str | None = None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
        identity: object | None = None,
        instrument_type: str | None = None,
    ) -> EtfDetails | None:
        self.fetch_context = (exchange, currency)
        if not exchange or not currency:
            return None
        return EtfDetails(provider="BlackRock Canada", source="test")


def test_composite_reicht_den_kontext_bis_zum_abruf_durch() -> None:
    """Das Protokoll zusagen und den Kontext dann fallen lassen, geht nicht.

    Der Composite nahm `exchange` und `currency` entgegen, nutzte sie für die
    Zuständigkeitswahl und rief die gewählte Quelle anschließend ohne sie auf.
    Bei den zwei heutigen Quellen fiel das nicht auf; eine dritte, die den
    Kontext zum Holen braucht, bekäme eine erfolgreiche Zuständigkeitsprüfung
    und danach nichts.
    """
    enricher = _ContextDependentEnricher()
    composite = CompositeEtfEnricher(enricher)

    details = composite.fetch_etf(
        None, symbol="XIC.TO", exchange="Toronto", currency="CAD"
    )

    assert enricher.fetch_context == ("Toronto", "CAD")
    assert details is not None
    assert details.provider == "BlackRock Canada"


class _StubEnricher:
    """Zuständigkeit und Antwort getrennt vorgebbar."""

    def __init__(self, responsible: bool, details: EtfDetails | None) -> None:
        self._responsible = responsible
        self._details = details
        self.asked = 0

    def is_responsible(
        self,
        isin: str | None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> bool:
        return self._responsible

    def fetch_etf(
        self,
        isin: str | None,
        symbol: str | None = None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
        identity: object | None = None,
        instrument_type: str | None = None,
    ) -> EtfDetails | None:
        self.asked += 1
        return self._details


def test_composite_fragt_nur_die_zustaendige_quelle() -> None:
    european = _StubEnricher(True, EtfDetails(provider="iShares"))
    overseas = _StubEnricher(False, EtfDetails(provider="Vanguard"))
    composite = CompositeEtfEnricher(european, overseas)

    details = composite.fetch_etf("IE00B4L5Y983")

    assert details is not None
    assert details.provider == "iShares"
    assert overseas.asked == 0  # nicht zuständig, also gar nicht erst gefragt


def test_composite_ist_zustaendig_wenn_eine_quelle_es_ist() -> None:
    composite = CompositeEtfEnricher(
        _StubEnricher(False, None), _StubEnricher(True, EtfDetails())
    )

    assert composite.is_responsible("US9229087690") is True


def test_composite_ohne_zustaendige_quelle_meldet_das_ehrlich() -> None:
    """Damit `_build` weiß: Hier gibt es nichts zu holen und nichts zu schützen."""
    composite = CompositeEtfEnricher(
        _StubEnricher(False, None), _StubEnricher(False, None)
    )

    assert composite.is_responsible("JP3633400001") is False
    assert composite.fetch_etf("JP3633400001") is None


def test_composite_geht_bei_ausfall_zur_naechsten_zustaendigen_quelle() -> None:
    """Ein Ausfall der ersten Quelle darf eine zweite nicht verhindern."""
    failed = _StubEnricher(True, None)
    fallback = _StubEnricher(True, EtfDetails(provider="Vanguard"))
    composite = CompositeEtfEnricher(failed, fallback)

    details = composite.fetch_etf("US9229087690")

    assert details is not None
    assert details.provider == "Vanguard"
    assert failed.asked == 1
