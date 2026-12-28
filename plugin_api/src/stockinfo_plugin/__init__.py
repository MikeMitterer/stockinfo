"""Der Plugin-Vertrag von StockInfo.

Dieses Paket enthält **nur** Verträge, Datentypen und Testwerkzeuge — keine
Anwendungslogik. Ein Plugin-Autor installiert es und hängt damit an ein paar
hundert Zeilen, nicht an der ganzen App. Was unter ``app/`` passiert, darf sich
ändern, ohne fremde Plugins zu brechen; was hier steht, nicht — dafür gibt es
`API_VERSION`.

Beispiel::

    from stockinfo_plugin import Resolver, ResolveRequest, Resolved, NotFound

    class MyResolver(Resolver):
        name = "my-resolver"

        def handles(self, request: ResolveRequest) -> bool:
            return bool(request.isin and request.isin.startswith("CA"))

        def resolve(self, request: ResolveRequest):
            ...
"""

from stockinfo_plugin.exchanges import ExchangeSpec, MicCoverage
from stockinfo_plugin.migrations import MigrationContext
from stockinfo_plugin.sources import (
    DailyCloseSource,
    FxSource,
    MetadataSource,
    QuoteSource,
    Resolver,
    Source,
)
from stockinfo_plugin.types import (
    API_VERSION,
    Cost,
    DailyBar,
    DailyRequest,
    DailyResult,
    DailySeries,
    FieldKind,
    FieldSpec,
    FxHistoryRequest,
    FxHistoryResult,
    FxPoint,
    FxRate,
    FxRequest,
    FxResult,
    FxSeries,
    Identity,
    IndexIdentity,
    IsinOnlyIdentity,
    ListedIdentity,
    NotFound,
    NotResponsible,
    PairIdentity,
    Quote,
    QuoteRequest,
    QuoteResult,
    Reading,
    Resolution,
    Resolved,
    ResolveRequest,
    Unavailable,
    Unit,
    Unsupported,
    Weight,
    convert,
    isin_of,
)

__all__ = [
    "MigrationContext",
    "ExchangeSpec",
    "MicCoverage",
    "API_VERSION",
    "Cost",
    "DailyBar",
    "DailyCloseSource",
    "DailyRequest",
    "DailyResult",
    "DailySeries",
    "FieldKind",
    "FieldSpec",
    "FxHistoryRequest",
    "FxHistoryResult",
    "FxPoint",
    "FxRate",
    "FxRequest",
    "FxResult",
    "FxSeries",
    "FxSource",
    "Identity",
    "IndexIdentity",
    "IsinOnlyIdentity",
    "ListedIdentity",
    "MetadataSource",
    "NotFound",
    "NotResponsible",
    "PairIdentity",
    "Quote",
    "QuoteRequest",
    "QuoteResult",
    "QuoteSource",
    "Reading",
    "Resolution",
    "Resolved",
    "ResolveRequest",
    "Resolver",
    "Source",
    "Unavailable",
    "Unit",
    "Unsupported",
    "Weight",
    "convert",
    "isin_of",
]
