"""ETF-Anreicherung (TER, Anbieter, Replikation, Fondsgröße) über justETF.

justETF wird gescraped — die Abfrage ist langsamer und fragiler als yfinance.
Daher strikt best-effort: bei jedem Fehler ``None`` und Weiterarbeit ohne
ETF-Extras.
"""

import re
from dataclasses import fields
from datetime import date, datetime
from typing import Any

import justetf_scraping
import structlog
from stockinfo_plugin.invariants import weights_problem
from stockinfo_plugin.types import Weight

from app.providers.base import EtfDetails

logger = structlog.get_logger()

# justETF listet ausschließlich europäische UCITS-ETFs. Deren Fonds-Domizil ist am
# ISIN-Länderpräfix erkennbar (EU + EEA + CH/UK). Für andere ISINs (US, CA, JP …) hat
# justETF keine Daten — dort wird gar nicht erst gescraped (spart einen langsamen,
# sicher fehlschlagenden Netz-Aufruf pro Refresh). Bewusst großzügige Allow-List, damit
# kein echter europäischer ETF verloren geht.
_EUROPEAN_DOMICILES = frozenset(
    {
        # EU
        "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR",
        "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK",
        "SI", "ES", "SE",
        # EEA
        "IS", "LI", "NO",
        # Schweiz, UK
        "CH", "GB",
    }
)


# Die Ausschüttungspolitiken, die justETF tatsächlich liefert.
#
# Bewusst eine geschlossene Zuordnung statt einer Präfixregel: Was hier nicht
# steht, ist keine Aussage, sondern ein unbekannter Wert — und der gehört als
# `None` gespeichert, nicht geraten.
_DISTRIBUTION_POLICIES = {
    "accumulating": True,
    "distributing": False,
}


def is_european_isin(isin: str) -> bool:
    """Prüft anhand des ISIN-Länderpräfix, ob ein europäisches UCITS-Domizil vorliegt.

    Args:
        isin: ISIN des Wertpapiers.

    Returns:
        ``True`` bei europäischem Domizil (EU/EEA/CH/UK), sonst ``False``.
    """
    return len(isin) >= 2 and isin[:2].upper() in _EUROPEAN_DOMICILES


# Währungen, in denen an europäischen Börsen notiert wird. 'GBp' ist Pence und
# steht neben 'GBP', weil beide vorkommen.
_EUROPEAN_CURRENCIES = frozenset(
    {"EUR", "CHF", "GBP", "GBp", "SEK", "DKK", "NOK", "PLN", "CZK", "HUF", "RON"}
)


def is_european_listing(
    *, exchange: str | None = None, currency: str | None = None
) -> bool:
    """Sieht dieses Listing nach einem europäischen Handelsplatz aus?

    Der Rückfall für Papiere **ohne ISIN**: Die Währung ist das belastbarere
    Merkmal — ein Kurs in CAD stammt von keiner europäischen Börse. Der
    Börsenname kommt aus der eigenen Tabelle (`EXCHANGES`) und dient als
    zweites Signal, wenn die Währung fehlt.

    Bewusst **keine** Vermutung ohne Anhaltspunkt: Ohne beides ist die Antwort
    ``False``, und das heißt „unbekannt", nicht „außereuropäisch". Der Aufrufer
    behandelt beide Quellen dann als unzuständig und schützt den gespeicherten
    Stand.

    Args:
        exchange: Anzeigename des Handelsplatzes, z.B. 'Xetra'.
        currency: Handelswährung des Kurses.

    Returns:
        ``True`` wenn Währung oder Börse europäisch sind.
    """
    if currency:
        return currency in _EUROPEAN_CURRENCIES
    if exchange:
        from app.exchanges import EXCHANGES

        return any(
            definition.name == exchange and definition.region in {"germany", "europe"}
            for definition in EXCHANGES.values()
        )
    return False


# Felder von `EtfDetails`, die die Antwort beschreiben, aber keine Kennzahl sind.
_NOT_METRICS = frozenset({"detail_readings", "holdings_date", "name", "source"})

# So nennt justETF den Rest einer Gewichtung. Er ist kein Land und kein Sektor
# und ergibt sich aus der Differenz zu 100 Prozent.
_REMAINDER = "Other"


def _has_metrics(details: EtfDetails) -> bool:
    """Trägt die Antwort mindestens eine Kennzahl?

    Die Kennzahlen ergeben sich aus den Feldern von `EtfDetails`; eine neue
    Kennzahl dort zählt damit ohne zweite Liste mit.
    """
    return any(
        getattr(details, field.name) is not None
        for field in fields(details)
        if field.name not in _NOT_METRICS
    )


class JustEtfProvider:
    """Reichert ETF-Daten anhand der ISIN über justETF (Scraping) an."""

    def is_responsible(
        self,
        isin: str | None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
    ) -> bool:
        """Führt justETF dieses Papier überhaupt?

        justETF ist eine Datenbank europäischer UCITS-Fonds. Für ein Papier
        mit US-, kanadischem oder sonstigem außereuropäischem Domizil gibt es
        dort nichts — und damit auch keinen gepflegten Stand, den eine leere
        Antwort schützen müsste.

        **Ohne ISIN entscheiden Börse und Währung.** Für `XIC.TO` nennt
        yfinance keine ISIN; bisher griff dann der konservative Pfad, und der
        Anbieter blieb dauerhaft leer. Dabei beantwortet `.TO` in CAD die
        Frage bereits: Dieses Papier steht nicht bei justETF. Die ISIN bleibt
        die genauere Angabe und schlägt beide, wenn sie da ist — ein irischer
        UCITS-ETF an der Londoner Börse ist ein Fall für justETF, egal wie die
        Börse heißt.

        Fehlt jeder Hinweis, gewinnt der Schutz: Ein europäischer ETF, dessen
        ISIN gerade fehlt, darf seine Kennzahlen nicht verlieren. Dann meldet
        **keine** Quelle Zuständigkeit, und `metadata_complete` bleibt
        ``False``.

        Args:
            isin: ISIN des Wertpapiers, sofern bekannt.
            exchange: Anzeigename des Handelsplatzes, z.B. 'Toronto'.
            currency: Handelswährung des Kurses.

        Returns:
            ``True`` bei europäischem Domizil.
        """
        if isin:
            return is_european_isin(isin)
        return is_european_listing(exchange=exchange, currency=currency)

    def fetch_etf(
        self,
        isin: str | None,
        symbol: str | None = None,
        *,
        exchange: str | None = None,
        currency: str | None = None,
        identity: object | None = None,
        instrument_type: str | None = None,
    ) -> EtfDetails | None:
        """Holt ETF-Zusatzdaten zu einer ISIN.

        Args:
            isin: ISIN des ETFs.
            symbol: Wird nicht gebraucht — justETF arbeitet über die ISIN. Das
                Argument steht nur im Protokoll, weil Yahoo als zweite Quelle
                ohne Symbol nichts abfragen kann.

        Returns:
            EtfDetails oder ``None``, wenn justETF nichts liefert bzw.
            fehlschlägt.
        """
        if not self.is_responsible(isin):
            # Nicht-europäische ISIN → justETF hat garantiert nichts, kein Scrape.
            logger.debug("justetf_skipped_non_european", isin=isin)
            return None

        try:
            # Ohne den Gettex-Kurs: Er kommt sonst per Extra-Request mit und
            # wird hier verworfen — der Kurs kommt von yfinance. Gemessen an
            # IE00B4L5Y983 kostete er rund die Hälfte der Scrape-Zeit
            # (Median 0,99 s mit, 0,53 s ohne), und das bei jedem Refresh.
            #
            # Ebenso ohne die vollständigen Länder- und Sektorlisten: Sie
            # kosten zwei weitere Abrufe je ETF. Die Profilseite nennt schon
            # die größten Anteile (T-98, Frage q-25).
            overview = justetf_scraping.get_etf_overview(
                isin, include_gettex=False, expand_allocations=False
            )
        except Exception as exc:
            logger.warning("justetf_fetch_failed", isin=isin, error=str(exc))
            return None

        if not overview:
            return None

        # get_etf_overview liefert ein TypedDict → Zugriff per dict.get().
        details = EtfDetails(
            ter=self._as_float(overview.get("ter")),
            provider=overview.get("fund_provider"),
            replication=self._as_replication(overview.get("replication")),
            # justETF liefert Millionen („EUR 22,638 m" → 22638.0); der Katalog
            # führt die Fondsgröße ebenfalls in Millionen.
            fund_size=self._as_float(overview.get("fund_size_eur")),
            fund_currency=overview.get("fund_currency"),
            fund_domicile=overview.get("fund_domicile"),
            name=overview.get("name"),
            volatility=self._as_float(overview.get("volatility_1y")),
            accumulating=self._as_accumulating(overview.get("distribution_policy")),
            countries=self._as_weights(overview.get("countries")),
            sectors=self._as_weights(overview.get("sectors")),
            holdings_date=self._as_date(overview.get("holdings_date")),
            source="yfinance+justetf",
        )
        if not _has_metrics(details):
            # Seite geladen, aber keine Kennzahl gelesen — etwa wenn justETF
            # den Seitenaufbau ändert. Als Antwort gewertet, überschriebe sie
            # den gespeicherten Stand mit leeren Werten; ``None`` lässt ihn
            # stehen.
            logger.warning("justetf_no_metrics", isin=isin)
            return None
        return details

    @staticmethod
    def _as_accumulating(policy: Any) -> bool | None:
        """Leitet aus der Ausschüttungspolitik ab, ob der ETF thesauriert.

        Bekannte Werte werden ausdrücklich zugeordnet, alles andere bleibt
        offen. Die frühere Regel — „beginnt mit accumul, sonst ausschüttend" —
        machte aus jedem unerwarteten Providerwert eine belastbare fachliche
        Aussage: eine Umbenennung, eine Übersetzung oder ein Feld mit
        Leerzeichen landete als „ausschüttend" in der Datenbank. ``None`` heißt
        „nicht gepflegt" und lässt sich von Hand nachtragen; ein falsches
        ``False`` sieht wie eine gesicherte Angabe aus.

        Args:
            policy: justETF-Feld ``distribution_policy`` (z.B. 'Accumulating',
                'Distributing').

        Returns:
            ``True`` bei thesaurierend, ``False`` bei ausschüttend, ``None``
            wenn unbekannt.
        """
        if not isinstance(policy, str):
            return None
        return _DISTRIBUTION_POLICIES.get(policy.strip().lower())

    @staticmethod
    def _as_weights(items: Any) -> tuple[Weight, ...] | None:
        """Die genannten Anteile ohne den Rest; ``None``, wenn keine brauchbaren da sind."""
        try:
            weights = tuple(
                Weight(name=item["name"], percentage=item["percentage"])
                for item in items or ()
                if item["name"] != _REMAINDER
            )
        except (KeyError, TypeError):
            return None
        return None if weights_problem(weights) else weights

    @staticmethod
    def _as_date(value: Any) -> date | None:
        """Der Stichtag der Bestände; justETF schreibt ihn als ``30/10/2026``."""
        try:
            return datetime.strptime(value, "%d/%m/%Y").date()
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _as_float(value: Any) -> float | None:
        """Konvertiert einen Wert defensiv nach float; ``None`` bei Fehler."""
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _as_replication(value: Any) -> str | None:
        """Setzt das Leerzeichen vor der Klammer, das justETF auslässt.

        justETF schreibt „Physical(Optimized sampling)"; angezeigt wird
        „Physical (Optimized sampling)".
        """
        if not isinstance(value, str):
            return None
        return re.sub(r"(\S)\(", r"\1 (", value)
