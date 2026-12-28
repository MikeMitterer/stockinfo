"""Der Startweg für Testinstanzen fremder Konsumenten hält (T-99).

Ein Konsument wie StockPortfolio braucht für seine Browserprüfungen ein
echtes StockInfo mit festen Testdaten, ohne Netz und mit Wegwerf-Datenbank.
Zugesagt ist dafür nur, was in `docs/rest-core-contract.md` unter
„Testinstanz für Konsumenten“ steht: der Startbefehl, `DATABASE_PATH`, die
Dateien im Datenverzeichnis und die HTTP-Routen. Dieser Test startet StockInfo
genau so, als eigenen Prozess, und kennt sonst nichts von der App.

Bricht er, bricht der Startweg für jeden Konsumenten. Eine Änderung daran ist
eine Vertragsänderung, keine interne.

**Kein Netz ist gemessen, nicht angenommen.** Zwei Fallen, weil eine nicht
reicht: Ein Audit-Hook im Kindprozess protokolliert jede Namensauflösung und
Verbindung über Python-Sockets, die nicht zum eigenen Rechner geht, und lässt
sie scheitern. yfinance fragt aber über libcurl (`curl_cffi`) an, und das
sieht der Hook nicht. Die Rotprobe holte damit einen echten Kurs. Deshalb
zeigt die Proxy-Umgebung zusätzlich auf einen lokalen Fallen-Proxy, der jede
Anfrage festhält und abweist. Was weder Python-Sockets noch die
Proxy-Umgebung nutzt, entgeht beiden. Der Hintergrund-Refresh beim Start
bleibt an, wie ihn ein Konsument vorfindet.
"""

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCES_TEMPLATE = ROOT / "examples" / "sources-standalone.yaml"
TEMPLATE_ASSET_PATH = "/data/assets-standalone.yaml"

# Die Daten bringt der Konsument mit; diese Werte gibt es nur hier.
CONSUMER_ASSETS = """\
version: 1
instruments:
  - id: test-etf
    identity: {kind: listed, isin: IE00B4L5Y983, ticker: EUNL, mic: XETR}
    name: Test ETF
    instrument_type: etf
    price: {value: 111.11, currency: EUR, as_of: "2026-11-27T17:30:00+01:00"}
    metadata: {ter_bps: 20, provider: Test Provider}
  - id: test-bond
    identity: {kind: isin_only, isin: DE0001102531}
    name: Test Bond
    instrument_type: bond
    history:
      currency: EUR
      closes:
        - {date: "2026-11-25", value: 98.5}
        - {date: "2026-11-26", value: 98.75}
        - {date: "2026-11-27", value: 99.25}
fx_rates:
  - base: USD
    quote: EUR
    rate: 0.8765
    as_of: "2026-11-27T17:30:00+01:00"
    history:
      - {date: "1998-11-30", rate: 0.85, substitute_currency: DEM}
      - {date: "1998-12-30", rate: 0.855, substitute_currency: DEM}
      - {date: "1999-01-29", rate: 0.878}
      - {date: "1999-03-31", rate: 0.931}
"""

# Läuft im Kindprozess vor jedem Import (`sitecustomize`). Audit-Ereignisse
# erfassen auch Verbindungen aus C-Erweiterungen und Bibliotheken.
NETWORK_GUARD = """\
import os
import sys

_LOCAL = {"127.0.0.1", "::1", "localhost", None}
_LOG = os.environ["NETWORK_ATTEMPTS"]


def _host_of(event, args):
    if event == "socket.getaddrinfo":
        host = args[0]
        return host.decode() if isinstance(host, bytes) else host
    if event == "socket.connect" and isinstance(args[1], tuple):
        return args[1][0]
    return None


def _guard(event, args):
    host = _host_of(event, args)
    if host in _LOCAL or event not in ("socket.getaddrinfo", "socket.connect"):
        return
    with open(_LOG, "a", encoding="utf-8") as log:
        log.write(f"{event} {host}\\n")
    raise OSError(f"network blocked in consumer test instance: {host}")


sys.addaudithook(_guard)
"""


PROXY_VARIABLES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@contextmanager
def trap_proxy(attempts: Path) -> Iterator[str]:
    """Ein Proxy, der nur mitschreibt: erste Anfragezeile ins Protokoll, dann zu."""
    listener = socket.create_server(("127.0.0.1", 0))
    listener.settimeout(0.2)
    stopped = threading.Event()

    def record() -> None:
        while not stopped.is_set():
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            with connection:
                connection.settimeout(2)
                try:
                    line = (
                        connection.recv(512)
                        .split(b"\r\n", 1)[0]
                        .decode(errors="replace")
                    )
                except OSError:
                    line = "(no request line)"
            with attempts.open("a", encoding="utf-8") as log:
                log.write(f"proxy {line}\n")

    worker = threading.Thread(target=record, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{listener.getsockname()[1]}"
    finally:
        stopped.set()
        worker.join(timeout=5)
        listener.close()


# Direkt zur Testinstanz, auch wenn die Shell einen Proxy setzt.
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(base: str, path: str, payload: dict | None = None) -> tuple[int, object]:
    request = urllib.request.Request(
        base + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )
    try:
        with DIRECT.open(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"null")


def prepare_data_dir(data_dir: Path) -> None:
    """Wie die Anleitung: Quellen aus der Vorlage, Testdaten vom Konsumenten."""
    data_dir.mkdir()
    assets = data_dir / "assets.yaml"
    assets.write_text(CONSUMER_ASSETS, encoding="utf-8")
    template = SOURCES_TEMPLATE.read_text(encoding="utf-8")
    assert TEMPLATE_ASSET_PATH in template, (
        "Quellenvorlage nennt den Dateipfad nicht mehr"
    )
    (data_dir / "sources.yaml").write_text(
        template.replace(TEMPLATE_ASSET_PATH, str(assets)), encoding="utf-8"
    )


@pytest.fixture
def instance(tmp_path) -> Iterator[tuple[str, Path, Path]]:
    """Eine Testinstanz über den dokumentierten Startbefehl; nur sie wird beendet."""
    data_dir = tmp_path / "stockinfo-test"
    prepare_data_dir(data_dir)
    guard_dir = tmp_path / "guard"
    guard_dir.mkdir()
    (guard_dir / "sitecustomize.py").write_text(NETWORK_GUARD, encoding="utf-8")
    attempts = tmp_path / "network-attempts.log"
    attempts.touch()
    with trap_proxy(attempts) as proxy:
        yield from run_instance(tmp_path, data_dir, guard_dir, attempts, proxy)


def run_instance(
    tmp_path: Path, data_dir: Path, guard_dir: Path, attempts: Path, proxy: str
) -> Iterator[tuple[str, Path, Path]]:
    port = free_port()
    skipped = {"REFRESH_ON_START", "NO_PROXY", "no_proxy"}
    environment = {
        key: value for key, value in os.environ.items() if key not in skipped
    }
    environment.update(
        DATABASE_PATH=str(data_dir / "stockinfo.db"),
        PYTHONPATH=str(guard_dir),
        NETWORK_ATTEMPTS=str(attempts),
        **dict.fromkeys(PROXY_VARIABLES, proxy),
    )
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--app-dir",
        str(ROOT),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    log = tmp_path / "server.log"
    with log.open("wb") as output:
        process = subprocess.Popen(
            command,
            cwd=data_dir,
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            assert process.poll() is None, log.read_text(encoding="utf-8")
            try:
                if call(base, "/ready")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.2)
        else:
            pytest.fail("Testinstanz nicht bereit:\n" + log.read_text(encoding="utf-8"))
        yield base, data_dir, attempts
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def test_testinstanz_liefert_kurs_verlauf_devisen_und_details_aus_der_datei_ohne_netz(
    instance,
):
    base, data_dir, attempts = instance

    status, sources = call(base, "/sources")
    assert status == 200
    assert sources["config_path"] == str(data_dir / "sources.yaml")
    assert sorted((entry["role"], entry["name"]) for entry in sources["sources"]) == [
        (role, "yaml-file")
        for role in sorted(("resolvers", "quotes", "daily", "etf_meta", "fx"))
    ]

    status, etf = call(base, "/instruments/intake", {"identifier": "IE00B4L5Y983"})
    assert status == 201, etf
    status, quote = call(base, "/quote/IE00B4L5Y983")
    assert status == 200, quote
    assert (quote["price"], quote["currency"], quote["name"]) == (
        111.11,
        "EUR",
        "Test ETF",
    )
    assert quote["details"]["ter"]["value"] == 0.2
    assert quote["details"]["provider"]["value"] == "Test Provider"

    # Ein neuer Kurs braucht keinen Neustart: Datei ändern, Papier neu abrufen.
    assets = data_dir / "assets.yaml"
    assets.write_text(
        assets.read_text(encoding="utf-8").replace("value: 111.11", "value: 1234.56"),
        encoding="utf-8",
    )
    status, refreshed = call(base, "/refresh/by-symbol/EUNL.DE", {})
    assert status == 200, refreshed
    assert refreshed["price"] == 1234.56

    status, _ = call(base, "/instruments/intake", {"identifier": "DE0001102531"})
    assert status == 201
    # Ohne `period` endet das Fenster einen Monat vor heute; die Tage in der
    # Datei sind fest und fielen dann irgendwann heraus.
    status, daily = call(base, "/quote/DE0001102531/daily?period=max")
    assert status == 200, daily
    assert [(point["date"], point["close"]) for point in daily] == [
        ("2026-11-25", 98.5),
        ("2026-11-26", 98.75),
        ("2026-11-27", 99.25),
    ]

    # Fehler, die StockInfo selbst meldet, kommen echt aus der Testinstanz.
    status, unknown = call(base, "/instruments/intake", {"identifier": "US5949181045"})
    assert (status, unknown["code"]) == (400, "instrument_not_found")

    status, fx = call(base, "/fx?base=USD&quote=EUR")
    assert status == 200, fx
    assert fx["rate"] == 0.8765

    # Die Beispielreihe zeigt beides, womit ein Konsument umgehen muss: eine
    # Ersatzreihe vor 1999 und einen Monat ohne Kurs.
    status, history = call(base, "/fx/history?base=USD&quote=EUR")
    assert status == 200, history
    assert history["source"] == "yaml-file"
    assert [point["date"] for point in history["points"]] == [
        "1998-11-30",
        "1998-12-30",
        "1999-01-29",
        "1999-03-31",
    ]
    assert history["missing_months"] == ["1999-02"]
    assert [segment["substitute_currency"] for segment in history["segments"]] == ["DEM", None]

    assert (data_dir / "stockinfo.db").is_file()
    assert attempts.read_text(encoding="utf-8") == ""
