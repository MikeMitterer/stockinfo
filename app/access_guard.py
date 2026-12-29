"""Welche Anfragen StockInfo überhaupt beantwortet — Hostname und Herkunft.

StockInfo hat keine Anmeldung. Ein Browser im Heimnetz erreicht es deshalb auch
im Auftrag einer fremden Webseite, die nebenbei offen ist. Zwei Prüfungen
verhindern das:

- **Hostname:** Zeigt ein fremder Name auf die Adresse von StockInfo
  (DNS-Rebinding), hält der Browser beide für dieselbe Webseite. Erlaubt sind
  deshalb nur Namen, die im öffentlichen DNS niemand registrieren kann, und
  die aus `ALLOWED_HOSTS`.
- **Herkunft:** Eine fremde Webseite kann Anfragen auslösen, auch wenn CORS sie
  die Antwort nicht lesen lässt. Abgewiesen wird jede, nicht nur eine
  verändernde: `GET /quote` legt Instrumente an, und eine Liste solcher Wege
  wäre beim nächsten Endpunkt unvollständig. Offen bleiben die Seiten selbst,
  damit ein Link von außen das Dashboard öffnet.

**Grenze:** Über `http://` an eine Adresse im Netz schickt der Browser kein
`Sec-Fetch-Site`. Unterdrückt die fremde Seite dann noch den `Referer`, sieht
ihr `GET` aus wie einer von `curl` und geht durch. Ein `POST` trägt immer einen
`Origin`.
"""

import html
import ipaddress
from collections.abc import Mapping
from urllib.parse import urlsplit

import structlog
from fastapi import Request, status
from fastapi.responses import HTMLResponse, JSONResponse, Response

from app.config import Settings
from app.migration_guard import static_allowlist
from app.models import ErrorDetail

logger = structlog.get_logger()

REASON_HOST_NOT_ALLOWED = "host_not_allowed"
REASON_FOREIGN_ORIGIN = "foreign_origin"

# Endungen, die für private Netze reserviert oder dort üblich und nicht
# öffentlich registrierbar sind. `host.docker.internal` fällt unter `.internal`.
PRIVATE_SUFFIXES = (".localhost", ".local", ".lan", ".internal", ".home.arpa")

# Was `Sec-Fetch-Site` für eigene Aufrufe nennt; `none` ist die Adresszeile.
OWN_SITES = frozenset({"same-origin", "none"})

DEFAULT_PORTS = {"http": 80, "https": 443}

# In einem fremden Rahmen ließen sich Klicks auf das Dashboard erschleichen.
FRAME_POLICY = "frame-ancestors 'self'"

# Dieselben Sätze wie `errors.reason` im Dashboard. Sie stehen auch hier, weil
# das Dashboard unter einem unbekannten Namen nicht geladen wird; ein Test hält
# beide gleich.
PAGE_TEXTS: dict[str, dict[str, str]] = {
    "de": {
        REASON_HOST_NOT_ALLOWED: (
            "StockInfo kennt den Hostnamen {host} nicht. Trag ihn in die Einstellung "
            "ALLOWED_HOSTS ein und starte StockInfo neu, oder öffne StockInfo über die IP-Adresse."
        ),
        REASON_FOREIGN_ORIGIN: (
            "StockInfo hat die Anfrage abgelehnt, weil sie von einer anderen Webseite kommt. "
            "Vertraust du ihr, trag ihre Adresse in die Einstellung CORS_ORIGINS ein und starte "
            "StockInfo neu."
        ),
    },
    "en": {
        REASON_HOST_NOT_ALLOWED: (
            "StockInfo does not know the hostname {host}. Add it to the setting ALLOWED_HOSTS "
            "and restart StockInfo, or open StockInfo by its IP address."
        ),
        REASON_FOREIGN_ORIGIN: (
            "StockInfo rejected the request because it comes from another website. If you trust "
            "it, add its address to the setting CORS_ORIGINS and restart StockInfo."
        ),
    },
}


def rejection(request: Request, settings: Settings) -> Response | None:
    """Die Ablehnung für eine Anfrage, die StockInfo nicht beantwortet.

    Args:
        request: Die eingehende Anfrage.
        settings: Liefert `ALLOWED_HOSTS`, `CORS_ORIGINS` und das Dashboard-Verzeichnis.

    Returns:
        `403` mit Kennung, im Browser als lesbare Seite; ``None``, wenn die
        Anfrage durchgeht.
    """
    host = request.headers.get("host", "")
    if not host_is_allowed(host, settings.allowed_hosts):
        return _refuse(request, REASON_HOST_NOT_ALLOWED, {"host": _hostname(host) or host})
    if is_foreign(request.headers, settings.cors_origins) and not _opens_a_page(request, settings):
        source = _source(request.headers)
        return _refuse(request, REASON_FOREIGN_ORIGIN, {"origin": source} if source else {})
    return None


def host_is_allowed(host: str, allowed_hosts: list[str]) -> bool:
    """Ob der `Host`-Header einen privaten oder eingetragenen Namen nennt.

    Ohne Header kommt die Anfrage nicht aus einem Browser.

    Args:
        host: Der Header, mit oder ohne Port.
        allowed_hosts: Namen aus `ALLOWED_HOSTS`; ``*.name`` steht für alle Namen darunter.
    """
    if not host:
        return True
    name = _hostname(host)
    if name is None:
        return False
    if "." not in name or name.endswith(PRIVATE_SUFFIXES) or _is_ip_address(name):
        return True
    return any(
        name.endswith(entry[1:]) if entry.startswith("*.") else name == entry
        for entry in allowed_hosts
    )


def is_foreign(headers: Mapping[str, str], allowed_origins: list[str]) -> bool:
    """Ob ein Browser die Anfrage im Auftrag einer fremden Webseite schickt.

    `Sec-Fetch-Site` geht vor, weil es auch hinter einem Proxy stimmt, der den
    `Host` austauscht. Fehlt es, zählt der Vergleich der Herkunft mit dem `Host`.
    Ohne jede Angabe ist es kein Browser, etwa `curl` oder ein Server.

    Args:
        headers: Die Header der Anfrage.
        allowed_origins: Die Ursprünge aus `CORS_ORIGINS`.
    """
    source = _source(headers)
    if "*" in allowed_origins or source in allowed_origins:
        return False
    site = headers.get("sec-fetch-site")
    if site is not None:
        return site not in OWN_SITES
    return source is not None and not _same_address(source, headers.get("host", ""))


def _source(headers: Mapping[str, str]) -> str | None:
    """Der Ursprung der Anfrage: `Origin`, sonst der Anfang des `Referer`."""
    if origin := headers.get("origin"):
        return origin
    scheme, separator, rest = headers.get("referer", "").partition("://")
    return f"{scheme}://{rest.split('/')[0]}" if separator else None


def _same_address(origin: str, host: str) -> bool:
    """Ob Ursprung und `Host` denselben Namen und Port nennen.

    Das Schema zählt nicht: Hinter einem Proxy mit TLS kommt die Anfrage als
    `http` an, der Ursprung heißt trotzdem `https://…`.
    """
    try:
        source, target = urlsplit(origin), urlsplit(f"//{host}")
        default = DEFAULT_PORTS.get(source.scheme)
        return source.hostname is not None and (source.hostname, source.port or default) == (
            target.hostname,
            target.port or default,
        )
    except ValueError:
        return False


def _hostname(host: str) -> str | None:
    """Der Name ohne Port, klein und ohne Punkt am Ende; ``None``, wenn keiner lesbar ist."""
    try:
        name = urlsplit(f"//{host}").hostname
    except ValueError:
        return None
    return name.rstrip(".") if name else None


def _is_ip_address(name: str) -> bool:
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return False
    return True


def _opens_a_page(request: Request, settings: Settings) -> bool:
    """Ob die Anfrage nur das Dashboard samt Dateien oder die API-Dokumentation lädt."""
    path = request.url.path
    return request.method in {"GET", "HEAD"} and (
        path == "/docs" or path in static_allowlist(settings.static_dir)
    )


def _refuse(request: Request, code: str, params: dict[str, str]) -> Response:
    logger.warning(code, path=request.url.path, method=request.method, **params)
    if "text/html" not in request.headers.get("accept", ""):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content=ErrorDetail(code=code, params=params).model_dump(),
        )
    language = "de" if request.headers.get("accept-language", "").lower().startswith("de") else "en"
    sentence = html.escape(PAGE_TEXTS[language][code].format(**params))
    return HTMLResponse(
        status_code=status.HTTP_403_FORBIDDEN,
        content=(
            f'<!doctype html><html lang="{language}"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width"><title>StockInfo</title>'
            '<body style="font: 1rem/1.5 system-ui; max-width: 40rem; margin: 3rem auto; padding: 0 1rem">'
            f"<h1>StockInfo</h1><p>{sentence}</p></body></html>"
        ),
    )
