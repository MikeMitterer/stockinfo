"""Was `404` und `502` an den Fehlerwegen bedeuten.

**Die Unterscheidung ist der ganze Ticketinhalt**, und sie lässt sich nur am
echten HTTP-Weg prüfen: Ob die App einen sauberen Nichttreffer von einer
Störung trennt, entscheidet sich in vier Schichten hintereinander — Plugin,
Adapter, Kaskade, Router. Ein Unit-Test in einer davon belegt für die anderen
drei nichts.

Geprüft wird deshalb je Route dasselbe Paar:

============ ================================================================
`404`        Die Kette ist **vollständig** durchgelaufen, jede Quelle hat
             geantwortet, keine führt die Sache. Das ist eine Auskunft.
`502`        Mindestens eine Quelle war gestört. Dann ist offen, ob es die
             Sache gibt — und ein `404` behauptete etwas, das die Kette gar
             nicht erhoben hat.
============ ================================================================

Dazu der gemischte Fall: **eine** gestörte Quelle neben einem sauberen
Nichttreffer ergibt `502`. Er ist der eigentliche Prüfstein, denn er
unterscheidet „irgendeine hat geantwortet" von „alle haben geantwortet".
"""

from collections.abc import Iterator
from pathlib import Path

import pytest
import structlog
from fastapi.testclient import TestClient
from stockinfo_plugin import Unavailable

from app.container import get_sources_config
from app.plugin_adapters import FxAdapter
from tests.app_client import app_on_volume, clear_service_caches

SAMPLE = Path(__file__).resolve().parent / "_resources" / "assets.yaml"

# Eine Quelle, die **gestört** ist: Sie ist zuständig und kann nicht antworten.
# Das Gegenstück zu `answers-never` aus `test_yaml_profile`, das sauber
# „habe ich nicht" sagt — der Unterschied zwischen beiden ist das Thema.
_DISTURBED = '''
from stockinfo_plugin import DailyCloseSource, FxSource, Unavailable


class Disturbed(DailyCloseSource, FxSource):
    """Zustaendig, aber gestoert — in beiden Rollen."""

    name = "disturbed"
    api_version = 2
    SUPPORTED_KINDS = frozenset({"listed", "pair", "isin_only"})
    SUPPORTED_TYPES = frozenset({"stock", "etf", "etc", "fund", "crypto", "bond"})

    def handles(self, request) -> bool:
        return True

    def fetch_daily(self, request):
        return Unavailable("Netz weg")

    def fetch_rate(self, request):
        return Unavailable("Netz weg")


SOURCES = [Disturbed]
'''

# Eine Quelle, die sauber „habe ich nicht" sagt.
_SILENT = '''
from stockinfo_plugin import DailyCloseSource, FxSource, NotFound


class Silent(DailyCloseSource, FxSource):
    """Zustaendig, hat die Sache aber nicht — sauberer Nichttreffer."""

    name = "silent"
    api_version = 2
    SUPPORTED_KINDS = frozenset({"listed", "pair", "isin_only"})
    SUPPORTED_TYPES = frozenset({"stock", "etf", "etc", "fund", "crypto", "bond"})

    def handles(self, request) -> bool:
        return True

    def fetch_daily(self, request):
        return NotFound()

    def fetch_rate(self, request):
        return NotFound()


SOURCES = [Silent]
'''

# Ein Resolver, dessen Ausnahme ein Geheimnis im Text trägt — wie ein Anbieter,
# der die aufgerufene URL samt Schlüssel in seine Fehlermeldung schreibt.
_SECRET = "SECRET-TOKEN-123"
_LEAKY = f'''
from stockinfo_plugin import Resolver


class Leaky(Resolver):
    """Zustaendig, wirft aber mit einem Schluessel in der Meldung."""

    name = "leaky"
    api_version = 2
    SUPPORTED_KINDS = frozenset({{"listed", "pair", "isin_only"}})
    SUPPORTED_TYPES = frozenset({{"stock", "etf", "etc", "fund", "crypto", "bond"}})

    def handles(self, request) -> bool:
        return True

    def resolve(self, request):
        raise RuntimeError("401 for https://api.example/v1?api_key={_SECRET}")


SOURCES = [Leaky]
'''

_BOND = "DE0001102531"


@pytest.fixture
def volume(tmp_path: Path) -> Path:
    """Ein Volume mit beiden Prüfquellen — **vor** dem Start abgelegt."""
    plugins = tmp_path / "plugins"
    plugins.mkdir()
    (plugins / "disturbed.py").write_text(_DISTURBED, encoding="utf-8")
    (plugins / "silent.py").write_text(_SILENT, encoding="utf-8")
    (plugins / "leaky.py").write_text(_LEAKY, encoding="utf-8")
    return tmp_path


@pytest.fixture
def client(volume: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with app_on_volume(volume, monkeypatch) as opened:
        yield opened


def _profile(volume: Path, chains: dict[str, list[str]]) -> None:
    """Schreibt eine Kette und baut sie neu — wie ein Neustart es täte.

    Die Ketten hängen an der **Identität** der Konfiguration; wird sie neu
    gelesen, baut die Registry neu. Ohne diesen Schritt misst jeder Test unten
    die Vorgabekette und damit das Netz.
    """
    lines = [f"{role}: [{', '.join(sources)}]" for role, sources in chains.items()]
    lines += ["", "providers:", "  yaml-file:", f"    path: {SAMPLE}"]
    (volume / "sources.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

    clear_service_caches()
    get_sources_config.cache_clear()


# ─── Die Tagesreihe ───────────────────────────────────────────────────────────


def test_ohne_reihe_und_ohne_stoerung_antwortet_die_route_mit_404(
    client: TestClient, volume: Path
) -> None:
    """Keine Quelle führt die Reihe — das ist eine Auskunft, kein Ausfall."""
    _profile(
        volume,
        {"resolvers": ["yaml-file"], "quotes": ["yaml-file"], "daily": ["silent"]},
    )

    response = client.get(f"/quote/{_BOND}/daily", params={"period": "1m"})

    assert response.status_code == 404, response.text
    assert response.json()["code"] == "daily_series_not_found"


def test_eine_stoerung_antwortet_mit_502(client: TestClient, volume: Path) -> None:
    """Die Gegenprobe: Gestört heißt weiterhin gestört."""
    _profile(
        volume,
        {"resolvers": ["yaml-file"], "quotes": ["yaml-file"], "daily": ["disturbed"]},
    )

    response = client.get(f"/quote/{_BOND}/daily", params={"period": "1m"})

    assert response.status_code == 502, response.text
    assert response.json()["code"] == "daily_source_unavailable"


def test_eine_stoerung_neben_einem_nichttreffer_bleibt_502(
    client: TestClient, volume: Path
) -> None:
    """**Der Prüfstein.** Eine der beiden Quellen war gestört.

    Vielleicht hätte gerade sie die Reihe gehabt. Ein `404` behauptete hier
    „gibt es nicht" auf einer Grundlage, die die Kette nicht erhoben hat.
    """
    _profile(
        volume,
        {
            "resolvers": ["yaml-file"],
            "quotes": ["yaml-file"],
            "daily": ["silent", "disturbed"],
        },
    )

    response = client.get(f"/quote/{_BOND}/daily", params={"period": "1m"})

    assert response.status_code == 502, response.text


# ─── Der Devisenkurs ──────────────────────────────────────────────────────────


def test_ein_nicht_gefuehrtes_paar_antwortet_mit_404(
    client: TestClient, volume: Path
) -> None:
    _profile(volume, {"fx": ["silent"]})

    response = client.get("/fx", params={"base": "CAD", "quote": "USD"})

    assert response.status_code == 404, response.text
    assert response.json()["code"] == "fx_pair_not_found"
    assert response.json()["params"] == {"base": "CAD", "quote": "USD"}


def test_eine_gestoerte_devisenquelle_antwortet_mit_502(
    client: TestClient, volume: Path
) -> None:
    _profile(volume, {"fx": ["disturbed"]})

    response = client.get("/fx", params={"base": "CAD", "quote": "USD"})

    assert response.status_code == 502, response.text
    assert response.json()["code"] == "fx_source_unavailable"


def test_eine_gestoerte_devisenquelle_neben_einem_nichttreffer_bleibt_502(
    client: TestClient, volume: Path
) -> None:
    _profile(volume, {"fx": ["silent", "disturbed"]})

    response = client.get("/fx", params={"base": "CAD", "quote": "USD"})

    assert response.status_code == 502, response.text


# ─── Die Kennung an der Eingangstür ───────────────────────────────────────────


# Jeder Weg, der eine ISIN annimmt, mit einer Anfrage, die eine unbrauchbare
# schickt. Dass keiner fehlt, prüft `test_jeder_weg_mit_einer_isin_steht_im_inventar`.
#
# Je Weg steht hier, **welche 422-Formen dort wirklich vorkommen** — gemessen,
# nicht angenommen. `ErrorDetail` an jedem, weil die gemeinsame Prüfung überall
# hängt; `HTTPValidationError` nur, wo FastAPI selbst prüft. Die frühere
# Fließtext-Form `DetailText` gibt es seit T-139 nicht mehr: Zeitfenster,
# Symbolformat und fehlende Kennung antworten ebenfalls als `ErrorDetail`.
ISIN_ROUTES = [
    ("/quote/{isin}", "get", {"ErrorDetail"}, {}),
    ("/quote/{isin}/daily", "get", {"ErrorDetail", "HTTPValidationError"}, {}),
    ("/quote/{isin}/history", "get", {"ErrorDetail", "HTTPValidationError"}, {}),
    ("/refresh/{isin}", "post", {"ErrorDetail"}, {}),
    ("/instruments/{isin}", "delete", {"ErrorDetail"}, {}),
    ("/analyze", "get", {"ErrorDetail"}, {"params": {"isin": "BTC-EUR"}}),
    (
        "/instruments/by-symbol/{symbol}/isin",
        "put",
        {"ErrorDetail", "HTTPValidationError"},
        {"json": {"isin": "BTC-EUR"}},
    ),
]


def _takes_isin(schema: dict, operation: dict) -> bool:
    """Nimmt der Weg eine ISIN an — im Pfad, als Parameter oder im Rumpf?"""
    if any(parameter["name"] == "isin" for parameter in operation.get("parameters", [])):
        return True
    content = operation.get("requestBody", {}).get("content", {})
    reference = content.get("application/json", {}).get("schema", {}).get("$ref", "")
    model = schema["components"]["schemas"].get(reference.rsplit("/", 1)[-1], {})
    return "isin" in model.get("properties", {})


def test_jeder_weg_mit_einer_isin_steht_im_inventar(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    accepting = {
        (path, method)
        for path, operations in schema["paths"].items()
        for method, operation in operations.items()
        if _takes_isin(schema, operation)
    }
    assert accepting == {(path, method) for path, method, *_ in ISIN_ROUTES}


def _declared_422_forms(schema: dict, path: str, method: str) -> set[str]:
    """Die im Vertrag zugesagten 422-Formen einer Route, als Namensmenge."""
    body = schema["paths"][path][method]["responses"]["422"]["content"]
    declared = body["application/json"]["schema"]
    variants = declared.get("anyOf", [declared])
    names = set()
    for variant in variants:
        reference = variant.get("$ref")
        names.add(reference.rsplit("/", 1)[-1] if reference else variant["title"])
    return names


def test_der_vertrag_nennt_je_route_alle_moeglichen_422_formen(
    client: TestClient,
) -> None:
    """**Der veröffentlichte Vertrag und die Laufzeit müssen übereinstimmen.**

    Die Laufzeitform allein genügt nicht: Ein Konsument liest OpenAPI. Stand
    dort nur `HTTPValidationError`, behandelte er einen Fall, den es so nicht
    gibt, und den echten nicht — bei grünem Schnappschuss, denn der vergleicht
    das Deklarierte mit sich selbst.

    Umgekehrt gilt dasselbe: Eine Route, die außer der ungültigen ISIN noch
    andere `422` erzeugen kann, darf nicht nur `ErrorDetail` zusagen. Ein
    Konsument, der danach seinen Parser baut, bricht am ersten Zeitfenster.
    """
    schema = client.get("/openapi.json").json()

    for path, method, expected, _ in ISIN_ROUTES:
        assert _declared_422_forms(schema, path, method) == expected, (
            f"{method.upper()} {path}"
        )


def test_jeder_isin_weg_liefert_zur_laufzeit_die_zugesagte_kennung(
    client: TestClient,
) -> None:
    """Alle Wege des Inventars, mit derselben unbrauchbaren ISIN.

    Die Gegenprobe zur Vertragsprüfung darüber: Dort steht, was zugesagt ist,
    hier, was ankommt. Beides getrennt zu prüfen ist der Punkt — ein Vertrag,
    der von der Laufzeit abweicht, ist schlimmer als keiner.

    Geprüft wird der **exakte** Rumpf: `["code"]` allein wäre auch bei
    `{"detail": {...}, "code": …}` grün.
    """
    for path, method, _, options in ISIN_ROUTES:
        url = path.format(isin="BTC-EUR", symbol="EUNL.DE")
        response = client.request(method, url, **options)
        assert response.status_code == 422, f"{method.upper()} {url}: {response.text}"
        assert response.json() == {
            "code": "invalid_isin_format",
            "params": {"isin": "BTC-EUR"},
        }, f"{method.upper()} {url}"


def _declared_502_model(schema: dict, path: str) -> str | None:
    """Das zugesagte Modell des `502` einer GET-Route, oder `None` ohne Zusage."""
    declared = schema["paths"][path]["get"]["responses"].get("502")
    if declared is None:
        return None
    return declared["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]


def test_kurs_und_historienwege_sagen_ihre_fehlerformen_zu(client: TestClient) -> None:
    """T-139 R1-F4: Was die Wege zur Laufzeit liefern, steht auch im Vertrag.

    Die Laufzeit belegen `test_der_text_einer_quellenausnahme_erreicht_keinen_aufrufer`
    (`502`) und die Anfragen unten (`422` am Symbolweg).
    """
    schema = client.get("/openapi.json").json()

    for path in ("/quote", "/quote/{isin}", "/quote/{isin}/history", "/quote/by-symbol/{symbol}/history"):
        assert _declared_502_model(schema, path) == "ErrorDetail", path
    for path in ("/quote", "/quote/by-symbol/{symbol}/history", "/quote/by-symbol/{symbol}/daily"):
        assert _declared_422_forms(schema, path, "get") == {"ErrorDetail", "HTTPValidationError"}, path

    for url, code in (
        ("/quote/by-symbol/a%20b/history", "invalid_symbol_format"),
        ("/quote/by-symbol/EUNL.DE/history?from=morgen", "invalid_timestamp"),
    ):
        response = client.get(url)
        assert response.status_code == 422, url
        assert response.json()["code"] == code, url


def test_der_text_einer_quellenausnahme_erreicht_keinen_aufrufer(
    client: TestClient, volume: Path
) -> None:
    """T-139: Kein Kurs-, Historien-, Refresh- oder Aufnahmeweg liefert den Ausnahmetext.

    Die Ausnahme einer Quelle landet über `plugin_guard` und die Kette im
    `QuoteUnavailableError`. Bis T-139 Runde 1 reiste dieser Text als
    `params.detail` mit — und mit ihm, was der Anbieter hineingeschrieben hat.
    """
    _profile(volume, {"resolvers": ["leaky"], "quotes": ["yaml-file"]})
    requests = [
        ("get", f"/quote/{_BOND}", None),
        ("get", f"/quote/{_BOND}/history", None),
        ("post", f"/refresh/{_BOND}", None),
        ("post", "/instruments/intake", {"identifier": _BOND}),
    ]

    for method, url, payload in requests:
        response = client.request(method, url, json=payload)
        assert response.status_code == 502, f"{method.upper()} {url}: {response.text}"
        assert response.json() == {
            "code": "quote_unavailable",
            "params": {"identifier": _BOND},
        }, f"{method.upper()} {url}"
        assert _SECRET not in response.text


# Metadatenquelle, die an einer Stelle mit einem Schlüssel im Text wirft.
# `Raising` als Klassenattribut wirft schon beim Lesen der Deklaration.
_LEAKY_SETUP = f'''
from stockinfo_plugin import MetadataSource


def fail(*_):
    raise RuntimeError("401 for https://api.example/v1?api_key={_SECRET}")


class Raising:
    __get__ = fail


class LeakySetup(MetadataSource):
    name = "leaky-setup"
    api_version = 2
    SUPPORTED_KINDS = frozenset({{"listed"}})
    SUPPORTED_TYPES = frozenset({{"etf"}})
    %s

    def handles(self, request) -> bool:
        return True

    def fetch(self, request):
        return None


SOURCES = [LeakySetup]
'''


@pytest.mark.parametrize(
    ("member", "code"),
    [
        ("__init__ = fail", "source_construction_failed"),
        ("FIELDS = Raising()", "source_fields_invalid"),
        ("EXCHANGES = Raising()", "source_exchanges_invalid"),
        ("configuration_problem = fail", "source_check_failed"),
    ],
)
def test_sources_nennt_eine_kennung_statt_des_ausnahmetexts(
    volume: Path, monkeypatch: pytest.MonkeyPatch, member: str, code: str
) -> None:
    """T-194: Die Auskunft nennt, was scheiterte; der volle Text steht im Protokoll."""
    (volume / "plugins" / "leaky_setup.py").write_text(_LEAKY_SETUP % member, encoding="utf-8")
    (volume / "sources.yaml").write_text(
        "resolvers: []\nquotes: [yaml-file]\ndaily: []\nfx: []\netf_meta: [leaky-setup]\n"
        f"providers:\n  yaml-file:\n    path: {SAMPLE}\n",
        encoding="utf-8",
    )

    with structlog.testing.capture_logs() as logs, app_on_volume(volume, monkeypatch) as opened:
        response = opened.get("/sources")

    entry = next(item for item in response.json()["sources"] if item["name"] == "leaky-setup")
    assert entry["configured"] is False
    assert entry["reason"] == {"code": code, "params": {}}
    assert _SECRET not in response.text
    assert any(_SECRET in str(line.get("error")) for line in logs), "der Text fehlt im Protokoll"


@pytest.mark.parametrize(
    "answer",
    ['raise RuntimeError("{0}")', 'return Unavailable("{0}")'],
    ids=["wirft", "meldet-ausfall"],
)
def test_analyze_nennt_den_ausfall_ohne_seinen_text(
    volume: Path, monkeypatch: pytest.MonkeyPatch, answer: str
) -> None:
    """T-194: Auch ein gemeldeter Ausfall trägt oft den Text einer Ausnahme."""
    source = _LEAKY.replace("import Resolver", "import Resolver, Unavailable")
    head = source.partition("        raise RuntimeError")[0]
    text = f"401 for https://api.example/v1?api_key={_SECRET}"
    (volume / "plugins" / "leaky.py").write_text(
        f"{head}        {answer.format(text)}\n\n\nSOURCES = [Leaky]\n", encoding="utf-8"
    )
    (volume / "sources.yaml").write_text(
        "resolvers: [leaky]\nquotes: [yaml-file]\ndaily: []\nfx: []\netf_meta: []\n"
        f"providers:\n  yaml-file:\n    path: {SAMPLE}\n",
        encoding="utf-8",
    )

    with structlog.testing.capture_logs() as logs, app_on_volume(volume, monkeypatch) as opened:
        response = opened.get("/analyze", params={"isin": _BOND})

    stage = response.json()["stages"][0]
    assert (stage["source"], stage["status"], stage["detail"]) == ("leaky", "error", None)
    assert _SECRET not in response.text
    assert any(_SECRET in str(line.get("error")) for line in logs), "der Text fehlt im Protokoll"


# Kurs- und Fondsdatenquelle mit derselben Antwort in beiden Rollen.
_ANSWERING = '''
from stockinfo_plugin import MetadataSource, NotFound, QuoteSource, Unavailable


class Answering(QuoteSource, MetadataSource):
    name = "answering"
    api_version = 2
    SUPPORTED_KINDS = frozenset({"listed"})
    SUPPORTED_TYPES = frozenset({"etf"})

    def handles(self, request) -> bool:
        return True

    def fetch_quote(self, request):
        %s

    def fetch(self, request):
        %s


SOURCES = [Answering]
'''
_FUND = "IE00B4L5Y983"


@pytest.mark.parametrize(
    ("quote", "readings", "status"),
    [
        ('raise RuntimeError("Netz weg")', 'raise RuntimeError("Netz weg")', "error"),
        ('return Unavailable("Netz weg")', 'return Unavailable("Netz weg")', "error"),
        ("return NotFound()", "return None", "empty"),
    ],
    ids=["wirft", "meldet-ausfall", "kennt-das-papier-nicht"],
)
def test_ein_ausfall_ist_in_der_analyse_kein_nichts_und_haelt_den_kurs_nicht_auf(
    volume: Path, monkeypatch: pytest.MonkeyPatch, quote: str, readings: str, status: str
) -> None:
    """T-196: Eine werfende Fondsdatenquelle ließ sogar die Kursabfrage mit 500 scheitern."""
    (volume / "plugins" / "answering.py").write_text(
        _ANSWERING % (quote, readings), encoding="utf-8"
    )
    (volume / "sources.yaml").write_text(
        "resolvers: [yaml-file]\nquotes: [answering, yaml-file]\ndaily: [yaml-file]\nfx: []\n"
        f"etf_meta: [answering]\nproviders:\n  yaml-file:\n    path: {SAMPLE}\n",
        encoding="utf-8",
    )

    with app_on_volume(volume, monkeypatch) as opened:
        stages = opened.get("/analyze", params={"isin": _FUND}).json()["stages"]
        answer = opened.get(f"/quote/{_FUND}")

    found = {(stage["role"], stage["source"]): stage["status"] for stage in stages}
    assert found[("quotes", "answering")] == status
    assert found[("etf_meta", "answering")] == status
    assert found[("quotes", "yaml-file")] == "ok", "die Ersatzquelle kam nicht dran"
    assert answer.status_code == 200, answer.text
    assert answer.json()["price"] is not None


def test_auch_eine_quelle_ohne_kapsel_nennt_ihren_ausfall_im_protokoll() -> None:
    """Die eingebauten Quellen sind nicht gekapselt; das Dashboard verweist trotzdem aufs Protokoll."""

    class Builtin:
        name = "builtin"

        def fetch_rate(self, request: object) -> Unavailable:
            return Unavailable("Kurs ohne Währung")

    with structlog.testing.capture_logs() as logs:
        answer = FxAdapter(Builtin(), "XETR").fetch_fx_rate("EUR", "USD")

    assert answer.disturbed
    assert [(line["event"], line["source"], line["error"]) for line in logs] == [
        ("source_unavailable", "builtin", "Kurs ohne Währung")
    ]


def test_ein_unbrauchbarer_waehrungscode_wird_mit_kennung_abgelehnt(
    client: TestClient,
) -> None:
    response = client.get("/fx", params={"base": "EURO", "quote": "USD"})

    assert response.status_code == 422, response.text
    assert response.json()["code"] == "invalid_currency_code"


# ─── Die Gegenprobe zur Prüfeinrichtung ───────────────────────────────────────


def test_das_profil_greift_wirklich(client: TestClient, volume: Path) -> None:
    """**Ohne diese Zeile beweist keine der obigen etwas.**

    Griffe `_profile` nicht, liefen alle Fälle gegen die Vorgabekette — und ein
    `404` oder `502` käme dann von irgendwoher. Diese Prüfung sagt, dass die
    geschriebene Kette wirklich die laufende ist.
    """
    _profile(volume, {"fx": ["silent"]})

    entries = client.get("/sources").json()["sources"]

    assert [entry["name"] for entry in entries if entry["role"] == "fx"] == ["silent"]
