"""Kursabfrage über yfinance (Yahoo Finance).

Nutzt ``fast_info`` für die robusten Kernwerte (Preis, Währung, Volumen) und
``get_info`` best-effort für Name und Kurszeitpunkt.
"""

import math
import re
from datetime import datetime, timezone
from typing import Any

import structlog
import yfinance as yf

from app.providers.base import QUOTE_TYPE_MAP, RawQuote, SourceAnswer

logger = structlog.get_logger()

# Yahoos Kürzel für MSCI-Indizes: Indexnummer, Währung, Variante (`STRD` ist
# der Kursindex, `NETR` und `GRTR` rechnen Dividenden ein). Ob der Code eine
# Währung ist, prüft wie bei jeder Antwort der Vertrag (`currency_problem`).
_MSCI_SYMBOL = re.compile(r"\^\d+-(?P<currency>[A-Z]{3})-(?:STRD|NETR|GRTR)")


class YFinanceProvider:
    """Holt aktuellen Kurs und Metadaten eines Symbols von Yahoo Finance."""

    def fetch_quote(self, symbol: str) -> RawQuote | None:
        """Fragt den aktuellen Kurs eines Symbols ab.

        **Seit T-23 erfüllt diese Methode nicht mehr das
        `QuoteProvider`-Protokoll des Core.** Sie ist die Anbindung darunter
        und wird von `app.plugins.yfinance_quotes.YFinancePlugin` mit einem
        Symbol gerufen; der Core spricht nur noch mit dem Adapter, und der
        bekommt die aufgelöste Identität statt eines Symbols — aus
        ``EUNL.DE`` ließe sich die Börse nicht eindeutig zurückgewinnen.

        Args:
            symbol: Yahoo-Symbol, z.B. 'SAP.DE' oder 'AAPL'.

        Returns:
            RawQuote mit Kurs/Metadaten oder ``None`` bei Fehler bzw. fehlendem
            Kurs.
        """
        try:
            ticker = yf.Ticker(symbol)
            fast = ticker.fast_info
            reported_price = self._fast_attr(fast, "last_price")
        except Exception as exc:
            logger.warning("fetch_quote_failed", symbol=symbol, error=str(exc))
            return None

        price = self._as_tradeable_price(reported_price)
        if price is None:
            logger.warning(
                "fetch_quote_no_price", symbol=symbol, raw=str(reported_price)
            )
            return None

        info = self._safe_info(ticker)
        quote_type = (self._fast_attr(fast, "quote_type") or "").upper()
        return RawQuote(
            symbol=symbol,
            price=price,
            quote_time=self._quote_time(info),
            currency=self._currency(fast, symbol),
            volume=self._as_int(self._fast_attr(fast, "last_volume")),
            # `shortName` ist gekürzt und auf feste Breite gefüllt („Apple Inc.
            #      R“); ohne `longName` ist der Name aus der Auflösung der bessere.
            name=info.get("longName"),
            type=QUOTE_TYPE_MAP.get(quote_type),
            exchange=self._fast_attr(fast, "exchange"),
            isin=self._safe_isin(ticker),
        )

    def fetch_daily_closes(
        self, symbol: str, start: str | None = None
    ) -> SourceAnswer[list[dict]]:
        """Holt echte Tages-Schlusskurse (EOD) von Yahoo Finance.

        Args:
            symbol: Yahoo-Symbol, z.B. 'VGWL.DE'.
            start: Optionales Startdatum (ISO, YYYY-MM-DD). Ohne start die volle
                verfügbare Historie.

        Returns:
            Die Reihe als ``{"date", "close", "currency"}``; die leere Liste,
            wenn Yahoo nichts führt. Ein Fehler (Netz, Rate-Limit) ist eine
            **Störung** und wird als solche gemeldet — der Aufrufer soll ihn
            nicht mit „keine Daten" verwechseln.
        """
        try:
            ticker = yf.Ticker(symbol)
            if start:
                history = ticker.history(start=start, interval="1d", auto_adjust=True)
            else:
                history = ticker.history(period="max", interval="1d", auto_adjust=True)
        except Exception as exc:
            logger.warning("fetch_daily_failed", symbol=symbol, error=str(exc))
            return SourceAnswer(disturbed=True)

        if history is None or history.empty:
            return SourceAnswer([])

        currency = self._currency(ticker.fast_info, symbol)
        rows: list[dict] = []
        for index, row in history.iterrows():
            close = row["Close"]
            if close != close:  # NaN
                continue
            rows.append(
                {
                    "date": index.date().isoformat(),
                    "close": float(close),
                    "currency": currency,
                }
            )
        return SourceAnswer(rows)

    def fetch_fx_rate(self, base: str, quote: str) -> SourceAnswer[float]:
        """Holt den Wechselkurs 1 base = ? quote von Yahoo (Symbol '{BASE}{QUOTE}=X').

        Returns:
            Der Kurs. **Zwei verschiedene Fehlschläge**: Wirft der Abruf, ist
            das eine Störung; antwortet Yahoo ohne Kurs, führt es das Paar
            schlicht nicht.
        """
        symbol = f"{base}{quote}=X"
        try:
            rate = self._fast_attr(yf.Ticker(symbol).fast_info, "last_price")
        except Exception as exc:
            logger.warning("fetch_fx_failed", pair=f"{base}{quote}", error=str(exc))
            return SourceAnswer(disturbed=True)
        rate = self._as_tradeable_price(rate)
        if rate is None:
            logger.warning("fetch_fx_no_rate", pair=f"{base}{quote}")
            return SourceAnswer()
        return SourceAnswer(rate)

    @staticmethod
    def _as_tradeable_price(value: Any) -> float | None:
        """Gibt einen brauchbaren Kurs zurück — oder ``None``.

        Geprüft wurde lange nur gegen ``None``. ``NaN`` und ``Infinity``
        überstehen aber jede Float-Konvertierung, kommen durch Pydantic, landen
        in SQLite und brechen spätestens bei strikter JSON-Serialisierung mit
        einem 500. Sie sehen dabei bis zuletzt wie Zahlen aus.

        Null und negative Werte sind fachlich ebenso wenig ein Kurs. Sie als
        gültig durchzulassen hieße, Renditen und Volatilität still zu
        verfälschen, statt den Wert als fehlend auszuweisen — und ein fehlender
        Kurs hat hier einen definierten Weg: den Cache-Rückfall.

        Args:
            value: Rohwert vom Provider.

        Returns:
            Der Kurs als ``float``, oder ``None`` wenn er unbrauchbar ist.
        """
        if value is None:
            return None
        try:
            price = float(value)
        except (TypeError, ValueError, OverflowError):
            # OverflowError: ein beliebig grosser Python-Integer laesst sich
            # nicht in float wandeln. Fachlich ist er kein Kurs — er darf aber
            # den Abruf nicht abbrechen, sondern nimmt den Weg jedes anderen
            # unbrauchbaren Werts. Dritte Fundstelle desselben Befunds aus
            # T-27a Runde 3.
            return None
        if not math.isfinite(price) or price <= 0:
            return None
        return price

    @staticmethod
    def _fast_attr(fast: Any, name: str) -> Any:
        """Liest ein FastInfo-Feld per Attribut-Zugriff; ``None`` bei Fehler.

        FastInfo liefert Werte nur über Attribute (snake_case), nicht über
        ``.get()`` mit snake_case-Keys.
        """
        try:
            return getattr(fast, name)
        except Exception:
            return None

    @classmethod
    def _currency(cls, fast: Any, symbol: str) -> str | None:
        """Die Handelswährung — von Yahoo, sonst aus dem Kürzel eines MSCI-Index.

        Yahoo nennt für MSCI-Indizes keine Währung (gemessen am 2026-12-28 an
        `fast_info`, `get_info` und den Metadaten der Historie). MSCI schreibt
        sie ins Kürzel: ``^990100-USD-STRD``. Für jedes andere Symbol bleibt
        eine fehlende Währung fehlend; geraten wird keine.
        """
        reported = cls._fast_attr(fast, "currency")
        if reported:
            return reported
        match = _MSCI_SYMBOL.fullmatch(symbol)
        return match["currency"] if match else None

    def _safe_info(self, ticker: Any) -> dict:
        """Liefert ``ticker.get_info()`` defensiv — leeres Dict bei Fehler."""
        try:
            return ticker.get_info() or {}
        except Exception as exc:
            logger.debug("get_info_failed", error=str(exc))
            return {}

    def _safe_isin(self, ticker: Any) -> str | None:
        """Liefert die ISIN defensiv; ``None`` bei Fehler oder Platzhalter '-'."""
        try:
            isin = ticker.isin
        except Exception:
            return None
        return isin if isin and isin != "-" else None

    @staticmethod
    def _quote_time(info: dict) -> str:
        """Bestimmt den Kurszeitpunkt aus ``info`` oder fällt auf 'jetzt' zurück."""
        epoch = info.get("regularMarketTime")
        if isinstance(epoch, (int, float)):
            return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat()
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _as_int(value: Any) -> int | None:
        """Konvertiert einen Wert defensiv nach int; ``None`` bei Fehler."""
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None
