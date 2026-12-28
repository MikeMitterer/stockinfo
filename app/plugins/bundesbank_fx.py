"""Historische Wechselkurse aus der Zeitreihen-Datenbank der Bundesbank.

Sie führt beide Reihen, die es für lange Zeiträume braucht: die
Referenzkurse der EZB seit 1999 und die amtliche Notiz der Frankfurter Börse
in D-Mark davor. Die EZB bietet ihre Reihe auch selbst an, ihre Schnittstelle
brauchte für dieselben Werte aber 13 bis 35 Sekunden (gemessen am 2026-12-28).

Den Euro gibt es seit dem 1. Januar 1999. Für die Zeit davor steht hier die
D-Mark an seiner Stelle, umgerechnet zum unwiderruflichen Festkurs. Solche
Punkte tragen `substitute_currency="DEM"`: Ein Euro-Anleger hatte damals keinen
Euro, und wer mit der Reihe rechnet, soll das sehen.

Es sind Tageskurse, keine Monatsmittel: Ein Mittel verfälscht jede Rechnung,
die Stände zum Monatsende vergleicht.
"""

import csv
import io
import re
from datetime import date

import httpx
import structlog
from stockinfo_plugin import (
    FxHistoryRequest,
    FxHistoryResult,
    FxPoint,
    FxRequest,
    FxResult,
    FxSeries,
    NotFound,
    NotResponsible,
    Unavailable,
)
from stockinfo_plugin.invariants import currency_problem
from stockinfo_plugin.sources import FxSource

logger = structlog.get_logger()

EURO = "EUR"
DEM = "DEM"

DEM_PER_EUR = 1.95583
"""Der Festkurs aus der Verordnung (EG) Nr. 2866/98."""

EURO_START = date(1999, 1, 1)

_URL = "https://api.statistiken.bundesbank.de/rest/data/BBEX3/{key}"
_REFERENCE_RATE_KEY = "D.{currency}.EUR.BB.AC.000"
_FRANKFURT_KEY = "D.{currency}.DEM.AA.AC.000"
_CSV = "application/vnd.bbk.data+csv;version=1.0.0"
_TIMEOUT_SECONDS = 20.0

_PerEuro = dict[date, float]
"""Tag → Einheiten einer Währung je Euro."""


class BundesbankPlugin(FxSource):
    """Referenzkurse der EZB und Frankfurter Notiz als eine Reihe.

    **Nur die Historie.** Den aktuellen Kurs überlässt die Quelle den anderen:
    Ein Referenzkurs erscheint einmal je Bankarbeitstag.
    """

    name = "bundesbank"
    cost = "free"
    api_version = 2

    def handles(self, request: FxRequest) -> bool:
        """Für den aktuellen Kurs nie zuständig."""
        return False

    def fetch_rate(self, request: FxRequest) -> FxResult:
        """Verweist auf die übrigen Quellen der Kette."""
        return NotResponsible(f"{self.name} liefert nur Kursreihen")

    def fetch_rate_history(self, request: FxHistoryRequest) -> FxHistoryResult:
        """Die ganze Reihe eines Paars, beide Abschnitte zusammen.

        Scheitert ein Abruf, gibt es keine Reihe: Ein Teil sähe vollständig aus
        und bliebe so im Cache.
        """
        base, quote = request.base, request.quote
        if base == quote or currency_problem(base) or currency_problem(quote):
            return NotResponsible(f"{self.name} führt {base}/{quote} nicht")
        try:
            euro_era = [_since_1999(currency) for currency in (base, quote)]
            if None in euro_era:
                return NotFound()
            mark_era = [_before_1999(currency) for currency in (base, quote)]
        except (httpx.HTTPError, ValueError) as error:
            logger.warning("bundesbank_failed", base=base, quote=quote, error=str(error))
            return Unavailable(f"{self.name}: {error}")

        substitute = DEM if EURO in (base, quote) else None
        points = (
            *_cross(*mark_era, origin="bundesbank", substitute_currency=substitute),
            *_cross(*euro_era, origin="ecb"),
        )
        return FxSeries(base=base, quote=quote, points=points) if points else NotFound()


def _cross(
    base_rates: _PerEuro | None,
    quote_rates: _PerEuro | None,
    *,
    origin: str,
    substitute_currency: str | None = None,
) -> list[FxPoint]:
    """Der Kurs des Paars an jedem Tag, an dem beide Seiten notieren.

    Die Seite des Euro ist leer: Sie gilt an jedem Tag und ist immer 1.
    """
    if base_rates is None or quote_rates is None:
        return []
    days = set(base_rates or quote_rates) & set(quote_rates or base_rates)
    return [
        FxPoint(
            day=day,
            rate=quote_rates.get(day, 1.0) / base_rates.get(day, 1.0),
            origin=origin,
            substitute_currency=substitute_currency,
        )
        for day in sorted(days)
    ]


def _since_1999(currency: str) -> _PerEuro | None:
    """Referenzkurse der EZB, oder ``None`` für eine Währung ohne Reihe."""
    if currency == EURO:
        return {}
    return _fetch(_REFERENCE_RATE_KEY.format(currency=currency), EURO, currency)


def _before_1999(currency: str) -> _PerEuro | None:
    """Frankfurter Notiz, umgerechnet auf den Euro, oder ``None`` ohne Reihe."""
    if currency == EURO:
        return {}
    dem_rates = _fetch(_FRANKFURT_KEY.format(currency=currency), currency, DEM)
    if dem_rates is None:
        return None
    return {day: DEM_PER_EUR / rate for day, rate in dem_rates.items() if day < EURO_START}


def _fetch(key: str, unit_currency: str, price_currency: str) -> dict[date, float] | None:
    """Lädt eine Reihe: was **eine** Einheit in der anderen Währung kostet.

    Der Titel nennt, für wie viele Einheiten die Zahlen gelten, etwa
    „CHF 100 = DEM ...“. Ein eigenes Feld gibt es dafür nicht.

    Returns:
        Kurs je Tag; ``None``, wenn die Bundesbank die Reihe nicht führt.

    Raises:
        ValueError: Einheit oder Kurse sind nicht lesbar — dann hat sich das
            Format geändert, oder die Antwort ist eine Fehlerseite.
    """
    response = httpx.get(
        _URL.format(key=key),
        # Ohne die Angabe kommt das deutsche Format: Semikolon und Dezimalkomma.
        params={"lang": "en"},
        headers={"Accept": _CSV},
        timeout=_TIMEOUT_SECONDS,
    )
    if response.status_code == httpx.codes.NOT_FOUND:
        return None
    response.raise_for_status()

    units = re.search(rf"{unit_currency} (\d+) = {price_currency}\b", response.text)
    rates: dict[date, float] = {}
    for row in csv.reader(io.StringIO(response.text)):
        # Kopf, Kommentare und Tage ohne Notiz (`.`) sind keine Kurse.
        try:
            day, rate = date.fromisoformat(row[0]), float(row[1])
        except (IndexError, ValueError):
            continue
        if rate > 0:
            rates[day] = rate
    if units is None or not rates:
        raise ValueError(f"Reihe {key} nicht lesbar")
    return {day: rate / int(units.group(1)) for day, rate in rates.items()}
