"""Langfrist-Historie — echte Tages-Schlusskurse (yfinance), inkrementell gecacht.

Die erste Anfrage holt die Historie von yfinance und legt sie in SQLite ab.
Folgende Anfragen liefern aus dem Cache und laden nur die Differenz (neue bzw.
fehlende Tage) nach — nicht jede Anfrage landet bei yfinance.
"""

from datetime import date, timedelta
from typing import Literal

from app.models import DailyPoint
from app.persistence.quote_store import QuoteStore
from app.providers.base import identity_from_row
from app.services.daily_sync import DailyCloseProvider, DailyCloseSync
from app.services.quote_cache import CachedQuoteService
from app.services.quote_service import QuoteUnavailableError


class DailySeriesNotFoundError(Exception):
    """Keine Quelle führt für dieses Papier eine Tagesreihe.

    **Der Unterschied zu `QuoteUnavailableError` ist der ganze Zweck.** Dort
    war mindestens eine Quelle gestört; hier haben alle geantwortet und keine
    hat die Reihe. Eine Anleihe ohne gepflegten Verlauf ist kein Ausfall, und
    ein Betreiber, der `502` liest, sucht den Fehler bei seiner Quelle statt in
    seiner Datei.
    """


Period = Literal["1w", "1m", "3m", "1y", "max"]
"""Die wählbaren Zeiträume; die Routen übernehmen sie von hier."""

DEFAULT_PERIOD: Period = "1m"

# Zeitraum-Kürzel → Anzahl Tage rückwärts, `None` = alles. Ein Kürzel ohne
# Eintrag bricht mit `KeyError` ab, statt still einen anderen Zeitraum zu liefern.
_PERIOD_DAYS: dict[Period, int | None] = {"1w": 7, "1m": 31, "3m": 93, "1y": 366, "max": None}


class DailyHistoryService:
    """Liefert Tages-Schlusskurse über einen Zeitraum, inkrementell gecacht."""

    def __init__(
        self,
        repository: QuoteStore,
        provider: DailyCloseProvider,
        quotes: CachedQuoteService,
    ) -> None:
        """
        Args:
            repository: SQLite-Persistenz (daily_closes).
            provider: Quelle für echte EOD-Kurse (yfinance).
            quotes: Dienst, um ein Instrument bei Bedarf erst anzulegen.
        """
        self._repository = repository
        self._sync = DailyCloseSync(repository, provider)
        self._quotes = quotes

    def get_daily(
        self,
        *,
        isin: str | None = None,
        symbol: str | None = None,
        period: Period = DEFAULT_PERIOD,
    ) -> list[DailyPoint]:
        """Gibt die Tages-Schlusskurse für den Zeitraum zurück.

        Raises:
            QuoteUnavailableError: Instrument unbekannt und nicht beschaffbar,
                oder mindestens eine befragte Quelle war gestört.
            DailySeriesNotFoundError: Die Kette ist vollständig durchgelaufen
                und keine Quelle führt diese Reihe.
        """
        instrument = self._quotes.ensure_instrument(isin=isin, symbol=symbol)
        desired_start = self._period_start(period)
        synced = self._sync.sync(
            instrument["id"],
            instrument["symbol"],
            desired_start,
            identity=identity_from_row(instrument),
            instrument_type=instrument.get("type"),
        )
        if not synced.is_hit:
            if synced.disturbed:
                raise QuoteUnavailableError(instrument["symbol"])
            raise DailySeriesNotFoundError(instrument["symbol"])
        rows = self._repository.get_daily_closes(instrument["id"], desired_start)
        return [self._to_point(row, instrument) for row in rows]

    @staticmethod
    def _to_point(row: dict, instrument: dict) -> DailyPoint:
        """Baut einen Tagespunkt und stellt seine Währung sicher.

        Der Vertrag macht `currency` bei `daily` zur Pflicht (siehe
        `contract/core-contract.json`), die gespeicherte Zeile kann sie aber
        leer haben: Nicht jede Quelle nennt sie je Tag, und
        `upsert_daily_closes` schreibt dann ``NULL``. Ausgeliefert wird
        deshalb die Währung des **Listings** — dieselbe Notiz, dieselbe
        Währung. Das ist kein Raten, sondern die Angabe von der Stelle, an der
        sie hingehört.

        Raises:
            QuoteUnavailableError: Auch das Instrument kennt keine Währung.
                Dann fehlt sie wirklich, und ein Punkt ohne sie ist für eine
                Depotrechnung wertlos.
        """
        currency = row["currency"] or instrument.get("currency")
        if currency is None:
            raise QuoteUnavailableError(
                f"{instrument['symbol']}: Tagespunkt {row['date']} ohne Währung"
            )
        return DailyPoint(date=row["date"], close=row["close"], currency=currency)

    @staticmethod
    def _period_start(period: Period) -> str | None:
        """Berechnet das Startdatum zu einem Zeitraum-Kürzel ('max' = None)."""
        days = _PERIOD_DAYS[period]
        return None if days is None else (date.today() - timedelta(days=days)).isoformat()
