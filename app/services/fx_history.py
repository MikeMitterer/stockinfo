"""Historische Wechselkurse: Cache vor der Quellenkette, Auswahl je Anfrage.

Gespeichert wird immer die **ganze** Reihe eines Paars in einer Zeile. Fenster
und Schrittweite sind eine Auswahl daraus; eine halb geladene Reihe kann so
nicht entstehen.
"""

from collections.abc import Sequence
from datetime import date, datetime, timezone
from itertools import groupby
from typing import Literal, Protocol

import structlog
from stockinfo_plugin import FxPoint, FxSeries

from app.models import FxHistory, FxHistoryPoint, FxHistorySegment
from app.providers.base import FxHistoryProvider, declared_name
from app.services.freshness import is_fresh
from app.services.fx_service import FxPairNotFoundError, FxUnavailableError

logger = structlog.get_logger()

Interval = Literal["month", "day"]


class FxHistoryRepository(Protocol):
    def get_fx_series(self, base: str, quote: str) -> dict | None: ...
    def save_fx_series(
        self, base: str, quote: str, series: dict, fetched_at: str, source: str | None
    ) -> None: ...


class FxHistoryService:
    """Liefert Kursreihen aus dem Cache oder von der ersten Quelle, die eine hat."""

    def __init__(
        self,
        providers: Sequence[FxHistoryProvider],
        repository: FxHistoryRepository,
        ttl_hours: int,
    ) -> None:
        """
        Args:
            providers: Die Devisenkette in der Reihenfolge aus `sources.yaml`.
            repository: Der Speicher für geladene Reihen.
            ttl_hours: Höchstalter einer Reihe, bevor neu geladen wird.
        """
        self._providers = tuple(providers)
        self._repository = repository
        self._ttl_hours = ttl_hours

    def get_history(
        self,
        base: str,
        quote: str,
        *,
        interval: Interval = "month",
        start: date | None = None,
        end: date | None = None,
    ) -> FxHistory:
        """Die Kurse 1 ``base`` = ? ``quote`` im Zeitfenster.

        Args:
            base: Ausgangswährung, Schreibweise egal.
            quote: Zielwährung, Schreibweise egal.
            interval: ``month`` nimmt den letzten Kurs je Monat, ``day`` alle.
            start: Erster Tag, einschließlich.
            end: Letzter Tag, einschließlich.

        Raises:
            FxUnavailableError: Eine Quelle war gestört, und nichts ist gespeichert.
            FxPairNotFoundError: Keine Quelle hat eine Reihe zu diesem Paar.
        """
        base, quote = base.upper(), quote.upper()
        if base == quote:
            raise FxPairNotFoundError(f"{base}{quote}")

        row = self._repository.get_fx_series(base, quote)
        cached, stale = True, False
        if row is None or not is_fresh(row["fetched_at"], self._ttl_hours):
            fetched = self._fetch(base, quote, has_fallback=row is not None)
            if fetched is not None:
                row, cached = fetched, False
            else:
                stale = True
        return FxHistory(
            base=base,
            quote=quote,
            interval=interval,
            source=row["source"],
            fetched_at=row["fetched_at"],
            cached=cached,
            stale=stale,
            **_select(row["series"], interval, start, end),
        )

    def _fetch(self, base: str, quote: str, *, has_fallback: bool) -> dict | None:
        """Fragt die Kette und speichert; ``None`` heißt „nimm den alten Stand"."""
        disturbed = False
        for provider in self._providers:
            answer = provider.fetch_fx_history(base, quote)
            if answer.is_hit:
                row = {
                    "series": _to_stored(answer.value),
                    "source": declared_name(provider),
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                }
                self._repository.save_fx_series(base, quote, **row)
                return row
            disturbed = disturbed or answer.disturbed

        if has_fallback:
            logger.warning("serving_stale_fx_history", base=base, quote=quote)
            return None
        if disturbed:
            raise FxUnavailableError(f"{base}{quote}")
        raise FxPairNotFoundError(f"{base}{quote}")


def _to_stored(series: FxSeries) -> dict:
    """Die Reihe als JSON-fähiges Objekt: Abschnitte und Punkte."""

    def provenance(point: FxPoint) -> tuple[str | None, str | None]:
        return point.origin, point.substitute_currency

    segments = []
    for (origin, substitute_currency), group in groupby(series.points, key=provenance):
        days = [point.day.isoformat() for point in group]
        segments.append(
            {
                "first_date": days[0],
                "last_date": days[-1],
                "origin": origin,
                "substitute_currency": substitute_currency,
            }
        )
    return {
        "segments": segments,
        "points": [[point.day.isoformat(), point.rate] for point in series.points],
    }


def _select(series: dict, interval: Interval, start: date | None, end: date | None) -> dict:
    """Reichweite, Abschnitte und das Fenster aus der gespeicherten Reihe.

    `missing_months` misst an der ganzen Reihe: Ein Monat fehlt nur, wenn es in
    ihm überhaupt keinen Kurs gibt, nicht weil das Fenster ihn anschneidet.
    """
    points = series["points"]
    first_date, last_date = points[0][0], points[-1][0]
    # ISO-Daten sortieren als Text wie als Datum.
    window_start = max(first_date, start.isoformat() if start else first_date)
    window_end = min(last_date, end.isoformat() if end else last_date)

    selected = [point for point in points if window_start <= point[0] <= window_end]
    if interval == "month":
        selected = list({_month(day): (day, rate) for day, rate in selected}.values())

    months_with_rate = {_month(day) for day, _ in points}
    return {
        "first_date": first_date,
        "last_date": last_date,
        "segments": [FxHistorySegment(**segment) for segment in series["segments"]],
        "points": [FxHistoryPoint(date=day, rate=rate) for day, rate in selected],
        "missing_months": [
            month
            for month in _months_between(window_start, window_end)
            if month not in months_with_rate
        ],
    }


def _month(day: str) -> str:
    """``1998-12-30`` → ``1998-12``."""
    return day[:7]


def _months_between(first_day: str, last_day: str) -> list[str]:
    """Alle Monate vom ersten bis zum letzten Tag; leer, wenn das Ende davor liegt."""
    if first_day > last_day:
        return []
    first, last = (
        day.year * 12 + day.month - 1 for day in map(date.fromisoformat, (first_day, last_day))
    )
    return [f"{index // 12:04d}-{index % 12 + 1:02d}" for index in range(first, last + 1)]
