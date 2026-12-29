"""Feldkatalog, Validierung und die einzige Merge-Regel für Detailwerte."""

import math
import re
from collections.abc import Iterable

from stockinfo_plugin import FieldSpec, Unit
from stockinfo_plugin.invariants import currency_is_wellformed, weights_problem
from stockinfo_plugin.types import MONEY_UNITS as CONTRACT_MONEY_UNITS
from stockinfo_plugin.types import convert

from app.detail_models import DetailDefinition, DetailInput, DetailScope, DetailValue

# Der geschlossene Kompatibilitätskatalog legt Zieleinheiten und Grenzen fest.
# Welche Felder bei einem Instrument gelten, deklarieren ausschließlich Quellen.
#
# Die Schlüssel sind zugleich die Kennzahlen, die von Hand nachgetragen werden
# können (`models.OVERRIDE_FIELDS` leitet sich daraus ab, in dieser Reihenfolge).
CANONICAL = {
    'ter': ('number', 'percent', 0, 5),
    'volatility': ('number', 'percent', 0, 500),
    'accumulating': ('boolean', None, None, None),
    'provider': ('text', None, None, None),
    'replication': ('text', None, None, None),
    # In Millionen; die Währung trägt jeder Wert selbst (justETF: EUR).
    # 2.000.000 entspricht 2 Billionen.
    'fund_size': ('number', 'millions', 0, 2_000_000),
    'fund_domicile': ('text', None, None, None),
    'fund_currency': ('text', None, None, None),
}

# Gewichtungen stehen nur im `details`-Container: Anders als die Kennzahlen
# oben haben sie weder Altspalte noch Feld auf oberster Ebene.
CATALOG = {
    **CANONICAL,
    'countries': ('weights', 'percent', None, None),
    'sectors': ('weights', 'percent', None, None),
}


def is_boolean_field(field: str) -> bool:
    """Ist das Kennzahlenfeld laut Katalog ein Wahrheitswert (heute `accumulating`)?"""
    return CANONICAL.get(field, (None,))[0] == 'boolean'


def needs_currency(field: str) -> bool:
    """Ist das Kennzahlenfeld laut Katalog ein Geldbetrag mit Währung (heute `fund_size`)?

    Die Währung steht in der Altspalte `fund_currency`.
    """
    return CANONICAL.get(field, (None, None))[1] in MONEY_UNITS

# Betragseinheiten als Katalogwerte; die Regel selbst steht im Plugin-Vertrag.
MONEY_UNITS = frozenset(unit.value for unit in CONTRACT_MONEY_UNITS)


def _check_spec(spec: FieldSpec) -> None:
    """Was an einer Deklaration unabhängig vom Katalog stimmen muss."""
    if not re.fullmatch(r'[a-z][a-z0-9_]*', spec.name):
        raise ValueError(f'Ungültiger lokaler Feldname: {spec.name}')
    if spec.kind == 'weights' and spec.unit is not Unit.PERCENT:
        raise ValueError(f'Gewichtung nicht in Prozent: {spec.name}')


def definitions_for(source: object) -> list[DetailDefinition]:
    """Normalisiert und validiert die Deklarationen eines Plugins beim Laden."""
    result = []
    names = set()
    for spec in getattr(source, 'FIELDS', ()):
        if spec.name == 'name':
            # Der Core-Name bleibt T-62; keine zweite editierbare Identität.
            continue
        _check_spec(spec)
        if spec.name in names:
            raise ValueError(f'Doppeltes Feld: {spec.name}')
        names.add(spec.name)
        kind = 'boolean' if spec.kind == 'bool' else spec.kind
        unit = spec.unit.value if spec.unit else None
        minimum, maximum = spec.plausible or (None, None)
        name = spec.name if spec.name in CATALOG else f'{source.name}.{spec.name}'
        if spec.name in CATALOG:
            expected_kind, expected_unit, minimum, maximum = CATALOG[spec.name]
            if kind != expected_kind:
                raise ValueError(f'Unverträglicher Typ für {spec.name}')
            if unit != expected_unit and (
                unit is None or expected_unit is None
                or convert(1.0, spec.unit, Unit(expected_unit)) is None
            ):
                raise ValueError(f'Unverträgliche Einheit für {spec.name}')
            unit = expected_unit
        elif not spec.label_en.strip():
            raise ValueError(f'Englische Beschriftung fehlt: {name}')
        types = spec.instrument_types
        supported = getattr(source, 'SUPPORTED_TYPES', frozenset())
        if types is not None and not types.issubset(supported):
            raise ValueError(f'Feld {name} deklariert nicht unterstützte Gattungen')
        result.append(DetailDefinition(
            name=name, kind=kind, unit=unit, minimum=minimum, maximum=maximum,
            label_en=spec.label_en or spec.name, label_de=spec.label_de,
            overridable=spec.overridable, sources=[source.name],
            currency_required=unit in MONEY_UNITS,
            scopes=[DetailScope(source=source.name,
                instrument_types=sorted(supported if types is None else types),
                identity_kinds=sorted(getattr(source, 'SUPPORTED_KINDS', ())))],
        ))
    return result


def merge_definitions(groups: Iterable[list[DetailDefinition]]) -> list[DetailDefinition]:
    """Führt Quellen in Vorrangfolge zusammen; Konflikte bleiben Fehler."""
    merged: dict[str, DetailDefinition] = {}
    for definitions in groups:
        for definition in definitions:
            previous = merged.get(definition.name)
            if previous is None:
                merged[definition.name] = definition.model_copy(deep=True)
                continue
            keys = ('kind', 'unit', 'overridable', 'currency_required')
            if any(getattr(previous, key) != getattr(definition, key) for key in keys):
                raise ValueError(f'Widersprüchliche Deklaration: {definition.name}')
            if definition.name not in CATALOG and (
                previous.label_en != definition.label_en or previous.label_de != definition.label_de
            ):
                raise ValueError(f'Widersprüchliche Bedeutung: {definition.name}')
            for scope in definition.scopes:
                if scope not in previous.scopes:
                    previous.scopes.append(scope)
            for source in definition.sources:
                if source not in previous.sources:
                    previous.sources.append(source)
    return list(merged.values())


# Warum ein Detailwert abgelehnt wird — jede Kennung mit `params.field`.
REASON_DETAIL_NUMBER_REQUIRED = 'detail_number_required'
REASON_DETAIL_BELOW_MINIMUM = 'detail_below_minimum'  # dazu `params.minimum`
REASON_DETAIL_ABOVE_MAXIMUM = 'detail_above_maximum'  # dazu `params.maximum`
REASON_DETAIL_BOOLEAN_REQUIRED = 'detail_boolean_required'
REASON_DETAIL_TEXT_REQUIRED = 'detail_text_required'  # dazu `params.max_length`
REASON_DETAIL_WEIGHTS_REQUIRED = 'detail_weights_required'
REASON_DETAIL_CURRENCY_CODE_REQUIRED = 'detail_currency_code_required'
REASON_DETAIL_CURRENCY_REQUIRED = 'detail_currency_required'
REASON_DETAIL_CURRENCY_NOT_ALLOWED = 'detail_currency_not_allowed'
REASON_DETAIL_NOT_DECLARED = 'detail_not_declared'
REASON_DETAIL_NOT_EDITABLE = 'detail_not_editable'

# Längster zulässiger Text eines Detailwerts. Der Satz zur Ablehnung bekommt
# ihn als `params.max_length`; die Kataloge schreiben ihn nicht ab.
TEXT_MAX_LENGTH = 1000


class DetailValueError(ValueError):
    """Ein Detailwert verletzt seine Definition — als **Kennung**, nicht als Satz.

    Weiter ein `ValueError`, damit Aufrufer, die Quellenwerte prüfen, ihn wie
    bisher fangen. Die REST-Wege bilden `code` und `params` unverändert auf
    `ErrorDetail` ab; der deutsche Satz, der bis T-139 hier stand, landete
    sonst in jeder Sprache der Oberfläche.

    Args:
        code: Eine der Kennungen `REASON_DETAIL_*`.
        field: Der Name des Detailfeldes.
        extra: Weitere Werte für den Satz, etwa die verletzte Grenze.
    """

    def __init__(self, code: str, field: str, **extra: str) -> None:
        super().__init__(code)
        self.code = code
        self.params = {'field': field, **extra}


def _check_number(definition: DetailDefinition, value: object) -> None:
    """Eine endliche Zahl (kein bool) innerhalb der Grenzen der Definition."""
    try:
        finite = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        finite = False
    if not finite:
        raise DetailValueError(REASON_DETAIL_NUMBER_REQUIRED, definition.name)
    if definition.minimum is not None and value < definition.minimum:
        raise DetailValueError(
            REASON_DETAIL_BELOW_MINIMUM, definition.name, minimum=_bound_text(definition.minimum)
        )
    if definition.maximum is not None and value > definition.maximum:
        raise DetailValueError(
            REASON_DETAIL_ABOVE_MAXIMUM, definition.name, maximum=_bound_text(definition.maximum)
        )


def _bound_text(bound: float) -> str:
    """Eine Grenze als Text für `params` — ganze Zahlen ohne `.0` und ohne Exponent."""
    return str(int(bound)) if float(bound).is_integer() else str(bound)


def _largest_first(definition: DetailDefinition, entry: DetailInput) -> DetailInput:
    """Eine brauchbare Gewichtung, der größte Anteil zuerst."""
    if weights_problem(entry.value):
        raise DetailValueError(REASON_DETAIL_WEIGHTS_REQUIRED, definition.name)
    ordered = sorted(entry.value, key=lambda share: share.percentage, reverse=True)
    return entry.model_copy(update={'value': ordered})


def validate_input(definition: DetailDefinition, entry: DetailInput) -> DetailInput:
    """Prüft manuelle Werte und normalisierte Quellenwerte ohne Typkoercion.

    Returns:
        Die Eingabe in der Form, in der sie gespeichert wird.
    """
    value = entry.value
    if value is None:
        return DetailInput(value=None)
    if definition.kind == 'number':
        _check_number(definition, value)
    elif definition.kind == 'boolean':
        if type(value) is not bool:
            raise DetailValueError(REASON_DETAIL_BOOLEAN_REQUIRED, definition.name)
    elif definition.kind == 'weights':
        entry = _largest_first(definition, entry)
    elif not isinstance(value, str) or not value.strip() or len(value) > TEXT_MAX_LENGTH:
        raise DetailValueError(
            REASON_DETAIL_TEXT_REQUIRED, definition.name, max_length=str(TEXT_MAX_LENGTH)
        )
    if definition.name == 'fund_currency' and not currency_is_wellformed(str(value)):
        raise DetailValueError(REASON_DETAIL_CURRENCY_CODE_REQUIRED, definition.name)
    if definition.currency_required and not currency_is_wellformed(entry.currency):
        raise DetailValueError(REASON_DETAIL_CURRENCY_REQUIRED, definition.name)
    if not definition.currency_required and entry.currency is not None:
        raise DetailValueError(REASON_DETAIL_CURRENCY_NOT_ALLOWED, definition.name)
    return entry


def merge_value(
    provider: dict | None, manual: dict | None, unit: str | None, *, manual_first: bool = False
) -> DetailValue:
    """Quellenwert gewinnt; False und 0 sind Werte, keine Lücken.

    Bei einer Gewichtung gewinnt der manuelle Wert (`manual_first`): Die Quelle
    nennt nur die größten Anteile, eine eigene Liste ersetzt sie bewusst.
    """
    provider = provider or {}
    manual = manual or {}
    has_manual = manual.get('value') is not None
    has_provider = provider.get('value') is not None and not (manual_first and has_manual)
    effective = provider if has_provider else manual
    return DetailValue(
        value=effective.get('value'), currency=effective.get('currency'), unit=unit,
        origin='provider' if has_provider else 'manual' if has_manual else None,
        source=provider.get('source') if has_provider else None,
        as_of=effective.get('as_of'), shadowed=has_provider and has_manual,
        manual_value=manual.get('value'), manual_currency=manual.get('currency'),
    )
