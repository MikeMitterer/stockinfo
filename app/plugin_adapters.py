"""Die Brücke zwischen Plugin-Vertrag und Core — und warum es sie geben muss.

Beide Seiten beschreiben dasselbe und sprechen verschieden:

    Core     handles(isin: str)          resolve_isin(isin) -> ResolvedInstrument
    Vertrag  handles(ResolveRequest)     resolve(ResolveRequest) -> Resolved

Ohne eine Brücke dazwischen bleibt der Plugin-Vertrag eine Hülle: Ein Plugin
kann geladen, geprüft und in `GET /sources` angezeigt werden — und beantwortet
trotzdem keine einzige Anfrage der App. Genau dieser Zustand war der schwerste
Befund aus Runde 1: Die Registry fand Plugins, der Core baute daneben weiter
seine nativen Klassen, und mein eigener „Auswahltest" hat die Lücke als
Eigenschaft festgeschrieben.

**Übersetzt wird an einer Stelle, und die Fachlogik wandert nicht mit.** Der
Adapter formt Anfragen und Antworten um; er entscheidet nichts über Börsen,
Symbole oder Zuständigkeit. Was er dafür braucht — die Bildung des
Anbieter-Symbols aus `ticker` und `mic` —, holt er aus `app.exchanges`, wo es
ohnehin steht.

**Warum die eingebauten Quellen denselben Weg nehmen.** Ein zweiter, direkter
Pfad für „unsere" Quellen wäre genau die Sonderbehandlung, die T-23 auflösen
soll: Wo der Vertrag zwickt, fiele es dann zuerst einem Fremden auf und nicht
uns.
"""

from __future__ import annotations

from dataclasses import fields
from datetime import date
from typing import Any

import structlog
from stockinfo_plugin.invariants import (
    fx_series_problem,
    identity_problem,
    resolution_problem,
    weights_problem,
)
from stockinfo_plugin.sources import Source
from stockinfo_plugin.types import (
    DailyRequest,
    DailySeries,
    FieldSpec,
    FxHistoryRequest,
    FxRate,
    FxRequest,
    FxSeries,
    Identity,
    IndexIdentity,
    IsinOnlyIdentity,
    NotFound,
    NotResponsible,
    PairIdentity,
    Quote,
    QuoteRequest,
    Reading,
    Resolved,
    ResolveRequest,
    Unavailable,
    Unit,
    Unsupported,
    convert,
)

from app.detail_models import DetailDefinition, DetailInput
from app.details import CANONICAL, definitions_for, validate_input
from app.error_text import error_text
from app.exchanges import EXCHANGES, exchange_name, pair_symbol, provider_alias
from app.models import ErrorDetail
from app.plugin_guard import GuardedSource
from app.providers.base import (
    INSTRUMENT_TYPES,
    EtfDetails,
    FxQuote,
    RawQuote,
    Resolution,
    ResolvedInstrument,
    SourceAnswer,
)

logger = structlog.get_logger()

# Die Quelle sagt selbst, was ihr fehlt; der Satz steht in `params.message`.
REASON_SOURCE_NOT_READY = "source_not_ready"
# Schon die Frage danach ist gescheitert.
REASON_SOURCE_CHECK_FAILED = "source_check_failed"


class _Adapter:
    """Was alle Adapter teilen: die gekapselte Quelle und ihr Lebenszyklus.

    **`close` gehört hierher und nicht in jede Unterklasse.** Runde 4 hat es
    nirgends durchgereicht: `close_all()` suchte die Methode am Adapter, fand
    sie nicht, und keine einzige Quelle wurde geschlossen — die öffentliche
    Zusage `Source.close()` blieb wirkungslos, obwohl sie inzwischen gerufen
    wurde. Vier Kopien derselben Weiterleitung wären die Antwort gewesen, bei
    der die vergessene die eine ist, auf die es ankommt.
    """

    def __init__(self, source: object, default_exchange: str) -> None:
        """
        Args:
            source: Das gekapselte Plugin.
            default_exchange: Die bevorzugte Börse aus den Einstellungen.
                Nicht jede Rolle braucht sie — die Signatur ist trotzdem für
                alle dieselbe, damit `build_chain` sie ohne Fallunterscheidung
                aufrufen kann.
        """
        self._source = source
        self._default_exchange = default_exchange

    @property
    def source(self) -> object:
        """Das gekapselte Plugin — für Diagnose und Tests."""
        return self._source

    @property
    def name(self) -> str:
        """Der Name des Plugins, für Protokoll und Anzeige."""
        return getattr(self._source, "name", type(self._source).__name__)

    def close(self) -> None:
        """Reicht das Herunterfahren an die Quelle durch."""
        close = getattr(self._source, "close", None)
        if callable(close):
            close()

    def _is_outage(self, answer: object) -> bool:
        """Konnte die Quelle nicht nachsehen? Der Grund steht dann im Protokoll.

        Bei einer gekapselten Quelle hat ihn die Kapsel schon geschrieben.
        """
        if not isinstance(answer, Unavailable):
            return False
        if not isinstance(self._source, GuardedSource):
            logger.warning("source_unavailable", source=self.name, error=answer.error)
        return True

    def _serves(self, identity: Identity, instrument_type: str | None) -> bool:
        """Bedient die Quelle diese Identitätsform und diese Gattung?

        **Ein grober Vorfilter, keine zweite Zuständigkeitsprüfung** (T-31).
        Er erspart der Kette die Frage an eine Quelle, die die Form gar nicht
        kennt — die eigentliche Entscheidung bleibt `handles` am Plugin.

        Der Ort ist bewusst *hier* und nicht vor dem Resolver: Eine
        `ResolveRequest` trägt weder `kind` noch Gattung, denn beide sind das
        **Ergebnis** der Auflösung. Für die Resolver-Rolle prüft der Vertrag
        stattdessen die Antwort gegen die Deklaration.

        Args:
            identity: Die Identität des Papiers.
            instrument_type: Die Gattung, falls bekannt.

        Returns:
            ``True``, wenn die Quelle gefragt werden darf.
        """
        source = unwrap(self._source)
        kinds = supported_kinds(source)
        if identity.kind not in kinds:
            logger.debug(
                "source_skipped_kind",
                source=self.name,
                kind=identity.kind,
                supported=sorted(kinds),
            )
            return False

        # **Eine unbekannte Gattung filtert nicht.** Solange niemand sie
        # festgestellt hat, wäre das Überspringen eine Entscheidung auf der
        # Grundlage einer Nichtangabe. Bis T-38 die Gattung zur Pflicht macht,
        # ist das der Normalfall und keine Nachlässigkeit.
        types = getattr(source, "SUPPORTED_TYPES", frozenset())
        if instrument_type is None:
            return True

        # **Eine leere Deklaration heißt „nichts zugesagt", nicht „alles"**
        # (Codex P1 `#3`). Das las sich bis Runde 4 als Durchlass, und
        # `YFinancePlugin` deklarierte deshalb gar keine Typen — die Zusage im
        # Vertrag war damit folgenlos, und wer sie las, wurde in die Irre
        # geführt. Eine Quelle, die eine bekannte Gattung bedienen will, sagt
        # es jetzt.
        if instrument_type not in types:
            logger.debug(
                "source_skipped_type",
                source=self.name,
                instrument_type=instrument_type,
                supported=sorted(types),
            )
            return False
        return True


def _symbol_of(answer: Resolved, fallback_isin: str) -> str:
    """Das Anzeigesymbol einer Antwort, deren Gattung StockInfo nicht führt.

    Sie wird nicht gespeichert — es geht allein darum, dass die Ablehnung das
    Papier beim Namen nennt, nach dem gefragt wurde.
    """
    identity = answer.identity
    if isinstance(identity, PairIdentity):
        return pair_symbol(identity.base, identity.quote_currency)
    if isinstance(identity, IsinOnlyIdentity):
        return identity.isin
    if isinstance(identity, IndexIdentity):
        return identity.index_symbol
    return identity.ticker or fallback_isin


def _instrument_from(answer: Resolved, *, fallback_isin: str) -> ResolvedInstrument:
    """Die Vertragsantwort in der Sprache des Core — je Identitätsform.

    **Das Anbieter-Symbol entsteht je Form verschieden**, und darum steht die
    Weiche hier statt an jeder Verwendung:

    * `listed` → `provider_alias`, die Alias-Tabelle der App.
    * `pair` → ``{base}-{quote_currency}``; dieselbe Schreibweise, die yfinance
      führt, und die einzige, die für ein Paar überhaupt eine ist.
    * `isin_only` → die ISIN selbst. Ein Papier ohne Handelsplatz und ohne
      Ticker hat kein Anbieter-Symbol; die ISIN ist das, woran es hängt.
    * `index` → das Kürzel, das die Quelle nennt.

    Args:
        answer: Die Antwort des Plugins, mit geprüfter Identität.
        fallback_isin: Die angefragte ISIN, falls die Antwort keine trägt.

    Returns:
        Das Instrument in der Form, die der Core und die Datenbank führen.
    """
    identity = answer.identity

    if isinstance(identity, PairIdentity):
        return ResolvedInstrument(
            symbol=pair_symbol(identity.base, identity.quote_currency),
            name=answer.name,
            type=answer.instrument_type,
            kind="pair",
            base=identity.base,
            quote_currency=identity.quote_currency,
        )

    if isinstance(identity, IsinOnlyIdentity):
        return ResolvedInstrument(
            symbol=identity.isin,
            isin=identity.isin,
            name=answer.name,
            type=answer.instrument_type,
            kind="isin_only",
        )

    if isinstance(identity, IndexIdentity):
        return ResolvedInstrument(
            symbol=identity.index_symbol,
            name=answer.name,
            type=answer.instrument_type,
            kind="index",
            index_symbol=identity.index_symbol,
        )

    return ResolvedInstrument(
        symbol=provider_alias(identity.ticker, identity.mic),
        # **`None`, nicht der Leerstring.** Der Symbolweg reicht als
        # `fallback_isin` ein `""` durch — es gibt dort keine angefragte ISIN.
        # Ohne die Normalisierung landet dieser Platzhalter in
        # `instruments.isin`, und die Spalte ist `TEXT UNIQUE`: Beliebig viele
        # `NULL` sind erlaubt, aber nur **ein** Leerstring. Das zweite
        # börsengehandelte Papier ohne ISIN scheiterte damit am `INSERT`.
        isin=identity.isin or fallback_isin or None,
        exchange=exchange_name(identity.mic),
        name=answer.name,
        type=answer.instrument_type,
        kind="listed",
        ticker=identity.ticker,
        mic=identity.mic,
    )


def unwrap(source: object) -> object:
    """Die Quelle unter Adapter und Kapsel — **eine** Stelle, die hindurchsieht.

    Eine gebaute Kette trägt seit T-23 bis zu zwei Schichten: die Kapsel für
    fremden Code und den Adapter in die Sprache des Core. Wer wissen will,
    *was* dort eigentlich steht — eine Diagnose, ein Test, ein Protokoll —,
    fragt hier und nicht mit `._source` an drei Stellen.

    Die Alternative wäre gewesen, jeder Aufrufer schält selbst. Genau das
    stand nach Runde 1 in zwei Testdateien, jeweils leicht verschieden.
    """
    seen = source
    while True:
        inner = getattr(seen, "source", None)
        if inner is None or inner is seen:
            return seen
        seen = inner


def supported_kinds(source: object) -> frozenset[str]:
    """Die Identitätsformen, die die Quelle unter Adapter und Kapsel deklariert.

    Ohne eigene Angabe gilt die Vorgabe des Vertrags (`Source.SUPPORTED_KINDS`).
    """
    return getattr(unwrap(source), "SUPPORTED_KINDS", Source.SUPPORTED_KINDS)


def configuration_problem_of(source: object) -> ErrorDetail | None:
    """Was die Quelle **jetzt** an ihrer Arbeit hindert — ``None`` heißt arbeitsfähig.

    Gefragt wird die Quelle unter Adapter und Kapsel: Die Auskunft gehört ihr,
    nicht der Übersetzungsschicht darüber. Auch das Fragen ist gekapselt: Eine
    Diagnose, die wirft, ist selbst ein Grund, die Quelle nicht zu nehmen —
    aber kein Grund, die App zu beenden.

    Den Satz der Quelle gibt `/sources` weiter: Sie schreibt ihn für den
    Betreiber. Der Text einer Ausnahme steht nur im Protokoll.
    """
    asked = unwrap(source)
    ask = getattr(asked, "configuration_problem", None)
    if not callable(ask):
        return None
    try:
        message = str(ask() or "")
    except Exception as error:  # noqa: BLE001 — fremder Code, jeder Fehler zählt
        logger.warning(
            "source_check_raised",
            source=getattr(asked, "name", type(asked).__name__),
            error=error_text(error),
        )
        return ErrorDetail(code=REASON_SOURCE_CHECK_FAILED)
    return ErrorDetail(code=REASON_SOURCE_NOT_READY, params={"message": message}) if message else None


class QuoteAdapter(_Adapter):
    """Ein Plugin der Kursrolle, in der Sprache des Core.

    **Der Core reicht seit T-23 die aufgelöste Identität herein, nicht mehr nur
    das Symbol.** Das ist die einzige Änderung an einer Core-Schnittstelle in
    diesem Ticket, und sie hat einen zwingenden Grund: Der Vertrag fragt mit
    `ticker` **und** `mic`, das Anbieter-Symbol entsteht erst daraus. Aus
    ``EUNL.DE`` wieder `('EUNL', 'XETR')` zu machen ginge nur über eine
    Rückwärtssuche in der Alias-Tabelle — und die ist nicht eindeutig: Ein
    Symbol ohne Suffix kann jeder US-Handelsplatz sein.

    Eine Umkehrung zu bauen, die in einem von sechs Fällen rät, wäre die
    schlechtere Wahl gewesen als eine Zeile im Aufrufer. Der Aufrufer **hat**
    die Identität; sie wegzuwerfen und danach zu erraten ist der Umweg.
    """

    def serves(self, instrument: ResolvedInstrument) -> bool:
        """Käme diese Quelle für dieses Papier infrage?

        Dieselbe Frage, die `fetch_quote` vor dem Abruf stellt — Form, Gattung
        und `handles()`, alle drei ohne Anfrage und ohne Kontingent.
        """
        identity = instrument.identity()
        if identity is None or not self._serves(identity, instrument.type):
            return False
        return bool(self._source.handles(QuoteRequest(identity=identity)))

    def disturbed(self) -> bool:
        """Meldet die Quelle gerade eine Störung?

        Dann lässt sich nicht sagen, ob sie dieses Papier bedient hätte — ihre
        Auskunft hängt an dem, was gerade nicht lesbar ist.
        """
        # Eine Diagnose, die wirft, zählt ebenfalls als „gestört".
        return configuration_problem_of(self._source) is not None

    def cacheable_for(self, instrument: ResolvedInstrument) -> bool:
        """Darf eine Antwort zu diesem Papier zwischengespeichert werden?

        Die Auskunft der Quelle selbst — die Kaskade fragt nur die erste, die
        für dieses Papier infrage kommt.
        """
        return bool(getattr(unwrap(self._source), "cacheable", True))

    def fetch_quote(self, instrument: ResolvedInstrument) -> RawQuote | None:
        """Der Kurs für den Core. **`None` heißt dort „kein Kurs"**, warum auch immer."""
        return self.answer_quote(instrument).value

    def answer_quote(self, instrument: ResolvedInstrument) -> SourceAnswer[RawQuote]:
        """Holt den Kurs zu einer aufgelösten Identität.

        Returns:
            `RawQuote` als Wert, oder keiner, wenn es ihn nicht gibt. Dann sagt
            `disturbed`, ob die Quelle ausgefallen ist; die Analyse zeigt den
            Unterschied.

            Gattung und Börse setzt der Adapter **nicht**: Sie sind
            Eigenschaften des Papiers und kommen aus der Auflösung. Den Namen
            reicht er weiter, wenn die Quelle einen nennt; Leerraum zählt
            nicht. Der Vorrang vor dem Namen aus der Auflösung steht im
            Service (``raw.name or resolved.name``).
        """
        identity = instrument.identity()
        if identity is None:
            logger.info("quote_without_identity", symbol=instrument.symbol)
            return SourceAnswer()

        # **Der Vorfilter — hier, nach der Auflösung.** Erst jetzt sind Form
        # und Gattung bekannt; vor dem Resolver wären sie es nicht gewesen. Eine
        # Quelle, die diese Form gar nicht bedient, kostet damit keine Anfrage
        # und kein Kontingent.
        if not self._serves(identity, instrument.type):
            return SourceAnswer()

        answer = self._source.fetch_quote(QuoteRequest(identity=identity))

        if isinstance(answer, Quote):
            return SourceAnswer(
                RawQuote(
                    symbol=instrument.symbol,
                    price=answer.price,
                    quote_time=answer.as_of.isoformat(),
                    currency=answer.currency,
                    volume=answer.volume,
                    name=(answer.name or "").strip() or None,
                    isin=instrument.isin,
                )
            )

        logger.info(
            "quote_not_available",
            source=self.name,
            symbol=instrument.symbol,
            outcome=type(answer).__name__,
        )
        return SourceAnswer(disturbed=self._is_outage(answer))


class DailyAdapter(_Adapter):
    """Ein Plugin der Historienrolle, in der Sprache des Core.

    **Diese Klasse fehlte, und das war kein Schönheitsfehler.** Runde 2 setzte
    `contract=True` an der yfinance-Quelle, ohne für `daily` und `fx` einen
    Adapter zu haben — der Core bekam damit das nackte Plugin und rief darauf
    `fetch_daily_closes`, das es nicht gibt. Ein `AttributeError` im Betrieb,
    und kein Test hat ihn gesehen, weil keiner diese beiden Rollen durch den
    Container geführt hat.
    """

    def fetch_daily_closes(
        self,
        symbol: str,
        start: str | None = None,
        *,
        identity: Identity | None = None,
        instrument_type: str | None = None,
    ) -> SourceAnswer[list[dict]]:
        """Die Tagesreihe in der Form, die der Core liest.

        **Die Identität kommt herein, sie wird nicht zurückgerechnet.**
        Runde 3 versuchte genau das und schaltete damit alle aliaslosen Börsen
        ab: Die fünf US-Plätze führen absichtlich keinen Alias, `AAPL/XNAS`
        wird als ``AAPL`` gespeichert — und ein Symbol ohne Punkt ergab
        sofort `None`, ohne den Anbieter je zu fragen. Gemessen: null Aufrufe.

        Args:
            symbol: Das Anbieter-Symbol; nur noch für Meldungen.
            start: Frühester Tag als ISO-Datum.
            identity: Die Identität des Papiers, in ihrer Form.
            instrument_type: Die Gattung, falls bekannt. **Sie kommt mit, seit
                der Vorfilter sie prüft**: Bis Runde 4 reichte diese Stelle
                stets `None` weiter und warf damit eine Angabe weg, die der
                Aufrufer bereits hatte.

        Returns:
            Zeilen mit ``date``, ``close`` und ``currency`` als Wert; ``[]``,
            wenn es im Zeitraum nichts gibt. Ohne Wert sagt `disturbed`, ob
            eine Störung vorlag — die Unterscheidung des Vertrags wird hier
            nicht eingeebnet.
        """
        if identity is None:
            logger.info("daily_without_identity", symbol=symbol)
            return SourceAnswer()
        if not self._serves(identity, instrument_type):
            return SourceAnswer()

        answer = self._source.fetch_daily(
            DailyRequest(
                identity=identity,
                start=date.fromisoformat(start) if start else None,
            )
        )
        # **Nur eine `DailySeries` ist eine Auskunft** — auch die leere. Sie
        # heißt „nachgesehen, in diesem Zeitraum nichts", und der Core drückt
        # das als `[]` aus.
        if isinstance(answer, DailySeries):
            return SourceAnswer(
                [
                    {
                        "date": bar.day.isoformat(),
                        "close": bar.close,
                        "currency": answer.currency,
                    }
                    for bar in answer.bars
                ]
            )
        # Jeder Nicht-Treffer lässt die nächste Quelle ran. **Nur `Unavailable`
        # ist dabei eine Störung** — `NotFound` und `NotResponsible` sind
        # vollständige Antworten, nur negative. Alle drei gleich zu melden
        # machte aus jedem Nichttreffer einen Ausfall.
        return SourceAnswer(disturbed=self._is_outage(answer))


class FxAdapter(_Adapter):
    """Ein Plugin der Devisenrolle, in der Sprache des Core."""

    def fetch_fx_rate(self, base: str, quote: str) -> SourceAnswer[FxQuote]:
        """Der Kurs samt Zeitpunkt der Quelle — und ob sein Ausbleiben eine Störung war.

        `NotFound` heißt „dieses Paar führe ich nicht" und ist eine Auskunft;
        `Unavailable` heißt „konnte nicht nachsehen". Der Unterschied entscheidet
        weiter oben zwischen `404` und `502`.

        `as_of` wird wie beim Kurs (`QuoteAdapter`) zu `quote_time`. Bis T-94
        ging hier nur die Zahl weiter, und der Dienst setzte den Abruf ein.
        """
        answer = self._source.fetch_rate(FxRequest(base=base, quote=quote))
        if isinstance(answer, FxRate):
            return SourceAnswer(FxQuote(rate=answer.rate, quote_time=answer.as_of.isoformat()))
        return SourceAnswer(disturbed=self._is_outage(answer))

    def fetch_fx_history(self, base: str, quote: str) -> SourceAnswer[FxSeries]:
        """Alle früheren Kurse eines Paars.

        Eine Reihe, die den Vertrag verletzt, zählt als Störung: Sie läge sonst
        im Cache und überschriebe dort eine brauchbare.
        """
        answer = self._source.fetch_rate_history(FxHistoryRequest(base=base, quote=quote))
        if isinstance(answer, FxSeries):
            problem = fx_series_problem(answer)
            if (answer.base, answer.quote) != (base, quote):
                problem = f"Antwort zu {answer.base}/{answer.quote}"
            if not problem:
                return SourceAnswer(answer)
            logger.warning(
                "fx_history_invalid", source=self.name, base=base, quote=quote, problem=problem
            )
            return SourceAnswer(disturbed=True)
        return SourceAnswer(disturbed=self._is_outage(answer))


class MetadataAdapter(_Adapter):
    """Ein Plugin der Metadatenrolle, in der Sprache des Core.

    Hier ist die Übersetzung am größten, und das ist kein Zufall: Die beiden
    Seiten schneiden die Daten verschieden. Der Core kennt einen Datensatz mit
    festen Feldern (`EtfDetails`), der Vertrag eine Liste von Messwerten
    (`Reading`) — Letzteres, damit ein Feld ankommen kann, das die App noch
    nicht kennt.

    Alle deklarierten Felder gelangen normalisiert in `detail_readings`.
    Bekannte Felder werden zusätzlich für die bestehenden Aufrufer projiziert.
    """

    def is_responsible(
        self,
        isin: str | None = None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> bool:
        """Fühlt sich diese Quelle für das Papier zuständig?

        **Über `handles` und sonst nichts.** Runde 4 erkannte hier per
        `getattr` ein zusätzliches `is_responsible` am Plugin — ein
        eingebauter Sondervertrag, den ein fremdes Plugin nicht hat. Damit war
        die behauptete einheitliche Schnittstelle keine.

        Der Kontext des Core geht stattdessen **in die Anfrage**: `currency`
        trägt `ResolveRequest` seit T-23, und der Anzeigename der Börse wird zu
        ihrem MIC.
        """
        return bool(self._source.handles(self._request(isin, None, exchange, currency)))

    def _request(
        self,
        isin: str | None,
        symbol: str | None,
        exchange: str | None,
        currency: str | None,
    ) -> ResolveRequest:
        """Der volle Kontext des Core als Anfrage des Vertrags.

        Der Core kennt die Börse als **Anzeigename** (``'Xetra'``), der Vertrag
        als MIC. Die Übersetzung steht hier, weil `EXCHANGES` sie hat — sie im
        Plugin zu wiederholen hieße, dieselbe Tabelle zweimal zu lesen.
        """
        mic = _mic_for_exchange(exchange) or self._default_exchange
        return ResolveRequest(
            isin=isin, symbol=symbol, preferred_mic=mic, currency=currency
        )

    def fetch_etf(
        self, isin: str | None, symbol: str | None = None, **context: Any
    ) -> EtfDetails | None:
        """Die Messwerte für den Core, der einen Ausfall nicht unterscheidet.

        Args:
            isin: ISIN des Papiers, sofern bekannt.
            symbol: Das Anbieter-Symbol.
            **context: Die übrigen Angaben von `answer_etf`.
        """
        return self.answer_etf(isin, symbol, **context).value

    def answer_etf(  # noqa: C901 - Prüfen, Umrechnen und Plausibilität je Messwert sind eine Kette; getrennt ginge die Reihenfolge verloren
        self,
        isin: str | None,
        symbol: str | None = None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
        identity: Identity | None = None,
        instrument_type: str | None = None,
    ) -> SourceAnswer[EtfDetails]:
        """Die Messwerte als Datensatz — **mit Umrechnung und Herkunft**.

        **`identity` und `instrument_type` seit T-31** (Codex `#4`, Runde 5).
        Ohne sie lief die Metadatenkaskade an der Fähigkeitsdeklaration
        vorbei: Eine Coin bekam justETF-Fragen, obwohl justETF `crypto` nie
        deklariert hat. Dass es fachlich nicht auffiel, lag an einer zweiten
        Prüfung im Service (`instrument_type == "etf"`) — eine Regel an zwei
        Orten, von denen nur eine die Zusage der Quelle liest.

        **Die Signatur ist die des Core, vollständig.** Runde 4 nahm nur
        `isin` an; jeder zuständige Pfad endete deshalb mit
        ``TypeError: unexpected keyword argument 'symbol'`` — die ETF-
        Anreicherung war im Betrieb abgeschaltet, und kein Test lief durch
        `CompositeEtfEnricher`.

        Das Symbol ist dabei nicht Beiwerk: Die Yahoo-Quelle braucht es für den
        Abruf. Ohne es kam dort ``None`` zurück, auch wenn sie zuständig war.

        Returns:
            `EtfDetails` mit den Feldern, die die App kennt, in **ihren**
            Einheiten. Ohne Wert, wenn die Quelle nichts liefert oder nicht
            zuständig ist.

            Ein Wert, dessen Einheit sich nicht umrechnen lässt (ein Betrag in
            Prozent), wird **nicht still übernommen**: Er fehlt, und der Grund
            steht im Protokoll. Eine falsche Zahl ist schlimmer als keine.

            Neue deklarierte Felder bleiben mit Namespace und Quelle erhalten.

            `disturbed` nur bei einem gemeldeten Ausfall. ``None`` von der
            Quelle zählt nicht dazu: Die eingebauten Quellen antworten so auch
            auf ein Papier, das sie nicht kennen.
        """
        # **Der Vorfilter, jetzt auch hier** (Codex `#4`). Eine Quelle, die
        # diese Gattung nicht deklariert hat, wird gar nicht erst gefragt —
        # keine Anfrage, kein Kontingent, keine TER-Frage an eine Anleihe.
        if identity is not None and not self._serves(identity, instrument_type):
            return SourceAnswer()

        request = self._request(isin, symbol, exchange, currency)
        if not self._source.handles(request):
            return SourceAnswer()
        readings = self._source.fetch(request)
        # Der Vertrag kennt hier kein `Unavailable`, die Kapsel macht es aber
        # aus jeder Ausnahme.
        if readings is None or self._is_outage(readings):
            return SourceAnswer(disturbed=readings is not None)
        definitions = {
            definition.name.split(".")[-1]: definition
            for definition in definitions_for(self._source)
            if identity is None or definition.applies(instrument_type, identity.kind)
        }
        normalized = {}
        values = {}
        for reading in readings:
            if reading.field == "name":
                values["name"] = reading.value
                continue
            definition = definitions.get(reading.field)
            if definition is None:
                continue
            entry = _normalized(reading, self._source.declared(reading.field), definition)
            if entry is None:
                continue
            normalized[definition.name] = entry.model_dump()
            if reading.as_of is not None:
                normalized[definition.name]["as_of"] = reading.as_of.isoformat()
            if definition.name in _METRIC_FIELDS:
                values[definition.name] = entry.value
        values["source"] = self.name
        values["detail_readings"] = {self.name: normalized}
        return SourceAnswer(EtfDetails(**values))


_METRIC_FIELDS = frozenset(CANONICAL) & {field.name for field in fields(EtfDetails)}
"""Kennzahlen, die `EtfDetails` für die bestehenden Aufrufer zusätzlich trägt."""


def _normalized(
    reading: Reading, declared: FieldSpec, definition: DetailDefinition
) -> DetailInput | None:
    """Ein Messwert in der Einheit des Katalogs, oder ``None``, wenn er nicht taugt."""
    value = reading.value
    if definition.kind == "weights" and not weights_problem(value):
        value = [{"name": share.name, "percentage": share.percentage} for share in value]
    elif value is not None:
        value = _in_catalog_unit(value, reading.unit or declared.unit, declared, definition)
        if value is None:
            return None
    try:
        return validate_input(definition, DetailInput(value=value, currency=reading.currency))
    except ValueError:
        return None


def _in_catalog_unit(
    value: object, given: Unit | None, declared: FieldSpec, definition: DetailDefinition
) -> object | None:
    """Prüft die Plausibilität in der Einheit der Quelle und rechnet dann um."""
    is_number = type(value) in (int, float)
    if given and not is_number and (definition.unit or (declared.unit and given != declared.unit)):
        return None
    plausible_value = convert(value, given, declared.unit) if is_number else value
    if plausible_value is None or not declared.is_plausible(plausible_value):
        return None
    if definition.unit and is_number:
        return convert(value, given, Unit(definition.unit))
    return value


def _mic_for_exchange(exchange: str | None) -> str | None:
    """Anzeigename einer Börse → MIC, oder ``None``.

    Die Gegenrichtung zu `EXCHANGES[mic].name`. Sie ist eindeutig, weil die
    Tabelle je Börse genau einen Namen führt — anders als beim Symbol, wo die
    Umkehrung nicht eindeutig ist.
    """
    if not exchange:
        return None
    for mic, definition in EXCHANGES.items():
        if definition.name == exchange:
            return mic
    return None


class ResolverAdapter(_Adapter):
    """Ein Plugin der Resolver-Rolle, in der Sprache des Core.

    Die Übersetzung ist hier verlustfrei, und das ist der Grund, warum diese
    Rolle die erste ist: Der Core fragt mit einer ISIN, der Vertrag mit einer
    `ResolveRequest` — die trägt dieselbe ISIN plus die bevorzugte Börse, und
    die kommt aus den Einstellungen.

    Zurück ist es ebenso gerade: `Resolved` trägt `ticker` und `mic`, und das
    Anbieter-Symbol entsteht daraus über `provider_alias` — dieselbe Funktion,
    die der Core-Resolver benutzt. Sie hier nachzubauen hieße, dieselbe Regel
    zweimal zu pflegen.
    """

    def _request(self, isin: str) -> ResolveRequest:
        """Die ISIN als Anfrage des Vertrags."""
        return ResolveRequest(isin=isin, preferred_mic=self._default_exchange)

    def handles(self, isin: str) -> bool:
        """Fühlt sich dieses Plugin für die ISIN zuständig?"""
        return bool(self._source.handles(self._request(isin)))

    def resolve_symbol(self, symbol: str) -> Resolution:
        """Löst über das **Symbol** auf — der Einstieg für Papiere ohne ISIN.

        `ResolveRequest` trägt `symbol` seit T-27a; gelesen hat es bis T-31
        niemand. Genau dieses Feld ist die Antwort auf Matrix `#5`: Ein Papier
        ohne ISIN — eine Coin — kann seine Gattung nur von einer Quelle
        erfahren, und ohne diesen Einstieg gab es keine Frage, die man ihr
        stellen konnte.

        Args:
            symbol: Das vom Nutzer genannte Symbol.

        Returns:
            Wie `resolve_isin`, nur mit dem Symbol als Frage.
        """
        request = ResolveRequest(
            symbol=symbol, preferred_mic=self._default_exchange
        )
        if not self._source.handles(request):
            return NotResponsible(reason=f"{self.name} führt {symbol} nicht")
        return self._translate(self._source.resolve(request), fallback_isin="")

    def resolve_isin(self, isin: str) -> Resolution:
        """Löst auf und übersetzt die Antwort.

        Returns:
            `ResolvedInstrument` bei einem Treffer. Die Fehlfälle werden
            **unverändert durchgereicht**: `app.providers.base.Resolution`
            benutzt für sie bereits `stockinfo_plugin.types`, der Vertrag ist
            an dieser Stelle also schon gemeinsam.

        Ein Treffer **ohne vollständige Identität** wird zu `NotFound`. Der
        Core baut aus `ticker` und `mic` das Symbol, mit dem er später den Kurs
        holt; fehlt eines von beiden, entstünde ein Symbol, das auf ein anderes
        Listing zeigt. Lieber keine Antwort als die falsche.
        """
        return self._translate(
            self._source.resolve(self._request(isin)), fallback_isin=isin
        )

    def _against_the_catalogue(self, answer: Unsupported) -> Resolution:
        """Eine Ablehnung der Quelle gegen den Katalog des Hosts halten.

        **Ein Plugin spricht nur über sich selbst.** „Ich führe keine
        Anleihen" ist eine Aussage über die Quelle, nicht über StockInfo — und
        wer sie unbesehen durchreicht, sagt dem Benutzer „Anleihen werden
        nicht unterstützt" über eine Gattung, die seit T-31 im Katalog steht
        und die eine andere Quelle liefern kann.

        Deshalb zwei Ausgänge, und die Grenze ist `INSTRUMENT_TYPES`:

        * **Gattung im Katalog** → `NotResponsible`. Die Quelle hat sich
          ehrlich für unzuständig erklärt; die Kette geht weiter, und bleibt
          sie leer, ist das ein 404 und keine Grundsatzaussage.
        * **Gattung außerhalb** → unverändert weiterreichen. Ein Terminkontrakt
          wird hier nicht geführt, und daran ändert keine weitere Quelle etwas.

        Args:
            answer: Die Ablehnung des Plugins.

        Returns:
            Die Ablehnung selbst oder ihre abgeschwächte Form.
        """
        if answer.instrument_type in INSTRUMENT_TYPES:
            logger.debug(
                "source_declines_known_type",
                source=self.name,
                instrument_type=answer.instrument_type,
            )
            return NotResponsible(
                reason=f"{self.name} führt {answer.instrument_type} nicht"
            )
        return answer

    def _translate(self, answer: object, *, fallback_isin: str) -> Resolution:  # noqa: PLR0911 - eine Rückgabe je Antwortart des Vertrags
        """Die Antwort des Plugins prüfen und in die Sprache des Core bringen.

        **Eine Fassung für beide Einstiege.** ISIN- und Symbolweg stellen
        verschiedene Fragen, aber sie bewerten dieselbe Antwort — und ein
        zweiter Prüfblock wäre die Stelle, an der eine der beiden Regeln beim
        nächsten Umbau fehlt.

        Geprüft wird dreierlei, jedes mit eigener Folge:

        1. **Ist es überhaupt eine Vertragsantwort?** Sonst ein Befund im
           Protokoll und `Unavailable` — die Kette geht weiter, aber es steht
           fest, wer sich nicht daran hält.
        2. **Trägt die Identität ihre Form vollständig?** Sonst `NotFound`:
           Lieber keine Antwort als eine halbe.
        3. **Hält die Antwort die Zusage der Quelle?** Beim Resolver ist das
           der einzig mögliche Ort — eine `ResolveRequest` trägt weder `kind`
           noch Gattung, beide sind das *Ergebnis*. Ein Vorfilter davor hätte
           nichts zu filtern gehabt.

        Args:
            answer: Was das Plugin geantwortet hat.
            fallback_isin: Die angefragte ISIN, falls die Antwort keine trägt.

        Returns:
            `ResolvedInstrument` bei brauchbarem Treffer, sonst der passende
            Fehlfall.
        """
        if isinstance(answer, Unsupported):
            return self._against_the_catalogue(answer)
        if isinstance(answer, (NotResponsible, NotFound, Unavailable)):
            return answer
        if not isinstance(answer, Resolved):
            logger.warning(
                "plugin_returned_unknown_type",
                source=self.name,
                got=type(answer).__name__,
            )
            return Unavailable(error=f"{self.name}: unerwartete Antwort")

        # **Zuerst der Katalog, dann die Form** (T-31, Matrix `#6`). Eine
        # Gattung, die StockInfo gar nicht führt, scheitert nicht an ihrer
        # Identität — sie scheitert an einer Entscheidung. Stünde die
        # Formprüfung davor, käme ein Terminkontrakt als `NotFound` heraus, und der
        # Benutzer läse „Symbol nennt keinen Handelsplatz": richtig beobachtet
        # und am Grund vorbei.
        #
        # Ebenso wenig ist es ein **Vertragsverstoß** der Quelle. Yahoo *darf*
        # einen Terminkontrakt finden; sie behauptet nur nicht, ihn zu bedienen.
        # Die Deklarationsprüfung unten würde daraus `Unavailable` machen und
        # damit einen Ausfall melden, den es nicht gibt.
        #
        # **Seit `Unsupported` im Vertrag steht, ist das Ergebnis hier dasselbe
        # wie oben** — und zwar aus einem Grund, nicht aus Bequemlichkeit: Ob
        # das Plugin selbst ablehnt („ich führe keine Futures") oder ob der
        # Host die Gattung nicht kennt, ist für den Benutzer dieselbe Auskunft.
        # Vorher entstand hier ein `ResolvedInstrument` **ohne Identität**, das
        # nur deshalb funktionierte, weil `quote_service` es zwei Ebenen später
        # noch einmal gegen denselben Katalog hielt. Zwei Stellen, eine Regel.
        if (
            answer.instrument_type is not None
            and answer.instrument_type not in INSTRUMENT_TYPES
        ):
            return Unsupported(
                instrument_type=answer.instrument_type,
                detail=f"{self.name}: {_symbol_of(answer, fallback_isin)}",
            )

        problem = identity_problem(answer.identity)
        if problem:
            logger.info(
                "resolve_without_identity", source=self.name, problem=problem
            )
            return NotFound()

        # **Die zweite Hälfte der Vollständigkeit** (T-38). Die Identität sagt,
        # *welches* Papier gemeint ist; Name und Gattung sagen, *was* es ist.
        # Bis T-38 prüfte der Host nur die erste Hälfte, und eine Antwort mit
        # leerem Namen kam durch — genau der stille Verlust aus dem UI-Lauf.
        #
        # **Ein Befund, kein Schweigen.** `Unavailable` und nicht `NotFound`:
        # Die Quelle hat das Papier gefunden und hält den Vertrag nicht ein.
        # Das ist ihr Fehler und keine Aussage über das Papier — dieselbe
        # Einordnung wie bei einer nicht deklarierten Form darunter. Die Kette
        # geht weiter, und eine vollständigere Quelle gewinnt.
        #
        # Der Eintrag nennt **Quelle und Feld**: „nicht angenommen" allein
        # hilft dem Betreiber nicht, wenn vier Quellen in der Kette stehen.
        incomplete = resolution_problem(answer)
        if incomplete:
            logger.warning(
                "plugin_answer_incomplete",
                source=self.name,
                problem=incomplete,
            )
            return Unavailable(error=f"{self.name}: {incomplete}")

        source = unwrap(self._source)
        declared_kinds = supported_kinds(source)
        if answer.identity.kind not in declared_kinds:
            logger.warning(
                "plugin_delivered_undeclared_kind",
                source=self.name,
                kind=answer.identity.kind,
                declared=sorted(declared_kinds),
            )
            return Unavailable(
                error=f"{self.name}: liefert {answer.identity.kind}, "
                f"deklariert {sorted(declared_kinds)}"
            )

        # **Auch die Gattung gegen die Zusage halten** — Codex' P1 `#3` aus
        # Runde 4. Ein `stock`-only-Resolver, der eine Anleihe liefert, kam
        # vorher als `bond` durch, und der Host hatte seine Kette auf etwas
        # anderes eingerichtet.
        # **`and declared_types` stand hier und schaltete die Prüfung
        # ausgerechnet bei der leeren Menge ab** (Codex, Runde 5). Eine Quelle
        # ohne jede Deklaration durfte damit alles liefern — genau das
        # Gegenteil dessen, was „nichts zugesagt" bedeutet, und dieselbe
        # Verwechslung von *leer* und *unbekannt*, die der Vorfilter eine
        # Ebene tiefer schon einmal gemacht hat.
        declared_types = getattr(source, "SUPPORTED_TYPES", frozenset())
        if (
            answer.instrument_type is not None
            and answer.instrument_type not in declared_types
        ):
            logger.warning(
                "plugin_delivered_undeclared_type",
                source=self.name,
                instrument_type=answer.instrument_type,
                declared=sorted(declared_types),
            )
            return Unavailable(
                error=f"{self.name}: liefert {answer.instrument_type}, "
                f"deklariert {sorted(declared_types)}"
            )

        return _instrument_from(answer, fallback_isin=fallback_isin)
