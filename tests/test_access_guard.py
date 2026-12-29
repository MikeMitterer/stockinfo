"""Fremde Webseiten lösen in StockInfo nichts aus und lesen nichts (T-193).

Jeder Test schickt eine Anfrage durch die echte App, mit den Headern, die ein
Browser in dieser Lage sendet. `Sec-Fetch-*` kommt nur über HTTPS und
`localhost`; über `http://` an eine Adresse im Heimnetz bleiben `Origin` und
`Referer`. Beide Lagen stehen deshalb je in den Tabellen.
"""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.access_guard import PAGE_TEXTS, REASON_FOREIGN_ORIGIN, REASON_HOST_NOT_ALLOWED
from app.config import Settings, get_settings
from app.main import app, mount_dashboard
from tests.app_client import app_on_volume
from tests.test_migration_reason_catalogue import reason_entries

EVIL = "http://evil.example"
ALLOWED = "http://localhost:5173"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Die App mit einem gebauten Dashboard und einem zusätzlich erlaubten Hostnamen."""
    static = tmp_path / "web"
    static.mkdir()
    (static / "index.html").write_text("<title>Dashboard</title>")
    monkeypatch.setenv("STATIC_DIR", str(static))
    monkeypatch.setenv("ALLOWED_HOSTS", '["stockinfo.example.org", "*.tail1234.ts.net"]')
    volume = tmp_path / "volume"
    volume.mkdir()
    (volume / "sources.yaml").write_text("quotes: []\nresolvers: []\ndaily: []\nfx: []\netf_meta: []\n")
    with app_on_volume(volume, monkeypatch) as opened:
        # Beim Import der App gab es das Verzeichnis noch nicht.
        assert mount_dashboard(app, str(static))
        mounted = app.router.routes[-1]
        yield opened
        app.router.routes.remove(mounted)


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({"Origin": EVIL, "Sec-Fetch-Site": "cross-site"}, id="fetch"),
        pytest.param({"Origin": EVIL}, id="fetch-ohne-sec-fetch"),
        pytest.param({"Origin": "null"}, id="formular-ohne-herkunft"),
        pytest.param({"Origin": "http://testserver:3000", "Sec-Fetch-Site": "same-site"}, id="anderer-port"),
        pytest.param({"Sec-Fetch-Site": "cross-site"}, id="bild"),
        pytest.param({"Referer": f"{EVIL}/"}, id="bild-ohne-sec-fetch"),
    ],
)
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/backups"),
        ("POST", "/refresh"),
        ("POST", "/migration/confirm"),
        ("GET", "/quote?symbol=EUNL.DE"),
        ("GET", "/quote/IE00B4L5Y983"),
        ("GET", "/instruments"),
    ],
)
def test_eine_fremde_webseite_wird_abgewiesen(client, method, path, headers) -> None:
    response = client.request(method, path, headers={"Content-Type": "text/plain", **headers})

    assert response.status_code == 403
    assert response.json()["code"] == REASON_FOREIGN_ORIGIN
    assert client.get("/backups").json()["backups"] == []


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="curl"),
        pytest.param({"Origin": "http://testserver"}, id="eigenes-dashboard"),
        pytest.param({"Origin": "https://testserver"}, id="proxy-mit-tls"),
        pytest.param({"Referer": "http://testserver/"}, id="eigenes-dashboard-get"),
        pytest.param({"Origin": "http://nas:9000", "Sec-Fetch-Site": "same-origin"}, id="proxy-mit-eigenem-host"),
        pytest.param({"Sec-Fetch-Site": "none"}, id="adresszeile"),
        pytest.param({"Origin": ALLOWED, "Sec-Fetch-Site": "cross-site"}, id="cors-origins"),
        pytest.param({"Referer": f"{ALLOWED}/", "Sec-Fetch-Site": "cross-site"}, id="cors-origins-get"),
    ],
)
def test_eigene_und_erlaubte_aufrufe_arbeiten(client, headers) -> None:
    assert client.post("/backups", headers=headers).status_code == 201
    assert client.get("/backups", headers=headers).status_code == 200


def test_ein_stern_in_cors_origins_erlaubt_jede_webseite(client, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "cors_origins", ["*"])

    assert client.post("/backups", headers={"Origin": EVIL}).status_code == 201


def test_eine_erlaubte_webseite_kann_die_ablehnung_lesen(client) -> None:
    """Sonst sähe sie statt Kennung und Grund nur einen Netzwerkfehler."""
    response = client.get("/instruments", headers={"Origin": ALLOWED, "Host": "evil.example"})

    assert response.status_code == 403
    assert response.headers["access-control-allow-origin"] == ALLOWED


@pytest.mark.parametrize("path", ["/", "/index.html", "/docs"])
@pytest.mark.parametrize(
    "headers",
    [{"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"}, {"Referer": f"{EVIL}/"}],
    ids=["https", "http"],
)
def test_ein_link_von_aussen_oeffnet_die_oberflaeche(client, path, headers) -> None:
    response = client.get(path, headers=headers)

    assert response.status_code == 200
    # In einem fremden Rahmen ließen sich Klicks auf die Oberfläche erschleichen.
    assert response.headers["content-security-policy"] == "frame-ancestors 'self'"


@pytest.mark.parametrize(
    "host",
    [
        "192.168.1.20:8000", "[::1]:8000", "[fd00::12]", "localhost:8000", "LOCALHOST.", "tower:8000",
        "tower.local", "nas.lan:8000", "host.docker.internal:8000", "nas.home.arpa",
        "stockinfo.example.org", "StockInfo.Example.org:443", "unraid.tail1234.ts.net",
    ],
)
def test_private_und_eingetragene_namen_gehen(client, host) -> None:
    assert client.get("/backups", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize(
    "host",
    [
        "evil.example", "evil.example:8000", "127.0.0.1.evil.example", "local.evil.example",
        "evil-local.example", "sub.stockinfo.example.org", "xtail1234.ts.net", "tail1234.ts.net",
        "[::1", "evil.example.",
    ],
)
@pytest.mark.parametrize("path", ["/", "/instruments"])
def test_ein_unbekannter_hostname_wird_abgewiesen(client, host, path) -> None:
    """DNS-Rebinding: Für den Browser ist die fremde Seite dann dieselbe Webseite."""
    response = client.get(path, headers={"Host": host, "Sec-Fetch-Site": "same-origin"})

    assert response.status_code == 403
    assert response.json()["code"] == REASON_HOST_NOT_ALLOWED


@pytest.mark.parametrize(("accepted", "language"), [("de-AT,de;q=0.9,en;q=0.8", "de"), ("fr,de", "en"), ("", "en")])
def test_im_browser_steht_ein_satz_in_seiner_sprache(client, accepted, language) -> None:
    """Das Dashboard kann den Satz nicht zeigen: Es wird unter dem Namen gar nicht geladen."""
    response = client.get(
        "/", headers={"Host": "nas.example", "Accept": "text/html,*/*", "Accept-Language": accepted}
    )

    assert response.status_code == 403
    assert f'<html lang="{language}">' in response.text
    assert "ALLOWED_HOSTS" in response.text and "nas.example" in response.text


def test_der_hostname_steht_maskiert_auf_der_seite(client) -> None:
    response = client.get("/", headers={"Host": "<b>x.example", "Accept": "text/html"})

    assert response.status_code == 403
    assert "<b>" not in response.text


@pytest.mark.parametrize("language", ["de", "en"])
def test_seite_und_dashboard_sagen_dasselbe(language) -> None:
    """Die Sätze stehen zweimal, weil das Dashboard dort nicht lädt; hier bleiben sie gleich."""
    catalogue = reason_entries(Path(f"dashboard/src/i18n/{language}.ts"), "  errors: {")

    for code, sentence in PAGE_TEXTS[language].items():
        assert re.sub(r"\s+", " ", catalogue[code]) == sentence


@pytest.mark.parametrize("entry", ["https://nas.example", "nas.example:8000", "nas.example/", "*", "", "*.*.example"])
def test_ein_wirkungsloser_hostname_bricht_den_start_ab(entry) -> None:
    with pytest.raises(ValidationError, match="ALLOWED_HOSTS"):
        Settings(_env_file=None, allowed_hosts=[entry])
