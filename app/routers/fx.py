"""Devisenkurs-Endpoints — 1 base = rate quote (base=von, quote=nach)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from stockinfo_plugin.invariants import currency_is_wellformed

from app.container import get_fx_history_service, get_fx_service
from app.models import ErrorDetail, FxHistory, FxRate
from app.routers.api_error import ApiError
from app.routers.validation import REASON_TIME_RANGE_REVERSED
from app.services.fx_history import FxHistoryService, Interval
from app.services.fx_service import (
    CachedFxService,
    FxPairNotFoundError,
    FxUnavailableError,
)

router = APIRouter(tags=["fx"])

# Die drei Lagen, die diese Route unterscheidet — als **Kennung**, nicht als
# deutscher Satz. `ErrorDetail` sagt zu: Der Server nennt den Code, den Satz
# bildet das UI. Ein deutscher Backendtext wäre in der englischen Oberfläche
# auch bei sauberem Parsen falsch.
REASON_INVALID_CURRENCY = "invalid_currency_code"
REASON_PAIR_NOT_FOUND = "fx_pair_not_found"
REASON_FX_UNAVAILABLE = "fx_source_unavailable"


FxDep = Annotated[CachedFxService, Depends(get_fx_service)]
FxHistoryDep = Annotated[FxHistoryService, Depends(get_fx_history_service)]

_ERROR_RESPONSES: dict[int | str, dict] = {
    404: {"model": ErrorDetail, "description": "Paar wird nicht geführt"},
    422: {"model": ErrorDetail, "description": "Kein Währungscode"},
    502: {"model": ErrorDetail, "description": "Quelle gestört"},
}


@router.get("/fx", response_model=FxRate, responses=_ERROR_RESPONSES)
def fx(service: FxDep, base: str, quote: str):
    """Liefert den Wechselkurs 1 base = ? quote.

    Beispiel: ``/fx?base=EUR&quote=USD`` → ~1,15 (1 EUR = 1,15 USD).

    **`404` und `502` sagen Verschiedenes.** Führt keine Quelle das Paar, ist
    die Kette vollständig durchgelaufen — das ist `404`. Ein `502` steht nur
    dort, wo mindestens eine Quelle gestört war. Beides auf einen Code zu legen
    schickt den Betreiber zur Fehlersuche bei einer Quelle, die nichts falsch
    gemacht hat.
    """
    with _pair_errors(base, quote):
        return service.get_rate(base, quote)


@router.get("/fx/history", response_model=FxHistory, responses=_ERROR_RESPONSES)
def fx_history(
    service: FxHistoryDep,
    base: str,
    quote: str,
    interval: Interval = "month",
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
):
    """Liefert frühere Wechselkurse 1 base = ? quote.

    Beispiel: ``/fx/history?base=USD&quote=EUR&from=1990-01-01``.

    ``interval=month`` nimmt den letzten Kurs jedes Monats, ``day`` alle. Tage
    und Monate ohne Kurs werden nicht aufgefüllt; fehlende Monate stehen in
    ``missing_months``. Abschnitte mit ``substitute_currency`` sind eine
    Ersatzreihe, etwa die D-Mark für den Euro vor 1999.
    """
    if start and end and start > end:
        raise ApiError(
            422, REASON_TIME_RANGE_REVERSED, {"from": start.isoformat(), "to": end.isoformat()}
        )
    with _pair_errors(base, quote):
        return service.get_history(base, quote, interval=interval, start=start, end=end)


def _is_currency(code: str) -> bool:
    """Ein Währungscode, auch in Kleinbuchstaben.

    `isascii`, weil Umwandeln Zeichen vermehren kann: Aus „ßa“ würde „SSA“.
    """
    return code.isascii() and currency_is_wellformed(code.upper())


@contextmanager
def _pair_errors(base: str, quote: str) -> Iterator[None]:
    """Prüft die Währungscodes und übersetzt die Fehler der Dienste."""
    if not _is_currency(base) or not _is_currency(quote):
        raise ApiError(422, REASON_INVALID_CURRENCY, {"base": base, "quote": quote})
    pair = {"base": base.upper(), "quote": quote.upper()}
    try:
        yield
    except FxPairNotFoundError as exc:
        raise ApiError(404, REASON_PAIR_NOT_FOUND, pair) from exc
    except FxUnavailableError as exc:
        raise ApiError(502, REASON_FX_UNAVAILABLE, pair) from exc
