"""Generische Detailpersistenz; alle Aufrufer teilen die Repository-Session.

Reiner ORM-Code: Das Schema der Detailtabellen steht beim übrigen DDL in
`db.py`.
"""

import json

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlmodel import Session, col

from app.detail_models import DetailDefinition
from app.details import CANONICAL, is_boolean_field, merge_value, needs_currency
from app.persistence.meta_store import get_meta, put_meta
from app.persistence.session import fetch_all
from app.persistence.tables import (
    DetailOverrideRecord,
    DetailValueRecord,
    InstrumentOverrideRecord,
    InstrumentRecord,
    table_of,
)


def migrate_legacy_values(session: Session) -> None:
    """Übernimmt alte Werte einmal verlustlos; alte Spalten bleiben nur Schemahülle.

    Schreibt über dieselben `put_provider` und `put_manual` wie das Repository.
    """
    if get_meta(session, 'details_migrated') is not None:
        return
    fund_currencies = {}
    columns = [col(InstrumentRecord.id), col(InstrumentRecord.source), col(InstrumentRecord.meta_fetched_at),
               *(col(getattr(InstrumentRecord, field)) for field in CANONICAL)]
    for row in fetch_all(session, select(*columns)):
        fund_currencies[row['id']] = row.get('fund_currency')
        for field in CANONICAL:
            value = row.get(field)
            if value is not None:
                if is_boolean_field(field):
                    value = bool(value)
                put_provider(session, row['id'], field, {
                    'value': value, 'source': row.get('source') or 'legacy',
                    'currency': row.get('fund_currency') if needs_currency(field) else None,
                    'as_of': row.get('meta_fetched_at'),
                })
    for row in fetch_all(session, select(table_of(InstrumentOverrideRecord))):
        for field in CANONICAL:
            value = row.get(field)
            if is_boolean_field(field) and value is not None:
                value = bool(value)
            currency = (row.get('fund_currency') or fund_currencies.get(row['instrument_id'])) if needs_currency(field) else None
            put_manual(session, row['instrument_id'], field, value, currency, row['updated_at'])
    # Nach erfolgreicher Übernahme existiert nur eine schreibbare Wahrheit.
    session.execute(update(InstrumentRecord).values({field: None for field in CANONICAL}))
    session.execute(delete(InstrumentOverrideRecord))
    put_meta(session, 'details_migrated', '1')


def sync_catalog(session: Session, definitions: list[DetailDefinition]) -> int:
    """Schema und monotonen Zähler atomar fortschreiben, auch bei Entfernung.

    Die Session muss mit `immediate=True` geöffnet sein: Zwei Prozesse sähen
    sonst denselben alten Stand und zählten beide von ihm aus weiter.
    """
    serialized = json.dumps([entry.model_dump() for entry in definitions], sort_keys=True)
    version = int(get_meta(session, 'details_version') or 0)
    if serialized != get_meta(session, 'details_schema'):
        version += 1
        put_meta(session, 'details_schema', serialized)
        put_meta(session, 'details_version', str(version))
    return version


def catalog(session: Session) -> list[DetailDefinition]:
    """Das validierte Profilschema der laufenden Instanz."""
    stored = get_meta(session, 'details_schema')
    return [DetailDefinition.model_validate(value) for value in json.loads(stored)] if stored else []


def put_provider(session: Session, instrument_id: int, field: str, entry: dict) -> None:
    """Speichert einen Quellenwert einschließlich expliziter Leerstelle."""
    statement = insert(DetailValueRecord).values(
        instrument_id=instrument_id, field=field, source=entry.get('source') or 'legacy',
        value=json.dumps(entry.get('value')), currency=entry.get('currency'), as_of=entry.get('as_of'))
    session.execute(statement.on_conflict_do_update(
        index_elements=['instrument_id', 'field', 'source'],
        set_={'value': statement.excluded.value, 'currency': statement.excluded.currency,
              'as_of': statement.excluded.as_of}))


def put_manual(session: Session, instrument_id: int, field: str, value, currency, as_of) -> None:  # noqa: ANN001
    """Null entfernt nur die manuelle Eingabe, niemals den Quellenwert."""
    if value is None:
        session.execute(delete(DetailOverrideRecord).where(
            col(DetailOverrideRecord.instrument_id) == instrument_id, col(DetailOverrideRecord.field) == field))
        return
    statement = insert(DetailOverrideRecord).values(
        instrument_id=instrument_id, field=field, value=json.dumps(value), currency=currency, as_of=as_of)
    session.execute(statement.on_conflict_do_update(
        index_elements=['instrument_id', 'field'],
        set_={'value': statement.excluded.value, 'currency': statement.excluded.currency,
              'as_of': statement.excluded.as_of}))


def read(session: Session, row: dict, *, effective: bool = False) -> dict:
    """Projiziert Quelle, Eingabe und wirksamen Wert aus demselben Speicher."""
    definitions = catalog(session)
    by_name = {definition.name: definition for definition in definitions}
    providers: dict[str, list[dict]] = {}
    for entry in fetch_all(session, select(table_of(DetailValueRecord)).where(col(DetailValueRecord.instrument_id) == row['id'])):
        entry['value'] = json.loads(entry['value'])
        providers.setdefault(entry['field'], []).append(entry)
    manual = {}
    for entry in fetch_all(session, select(table_of(DetailOverrideRecord)).where(col(DetailOverrideRecord.instrument_id) == row['id'])):
        entry['value'] = json.loads(entry['value'])
        manual[entry['field']] = entry
    applicable = {definition.name for definition in definitions if definition.applies(row.get('type'), row.get('kind'))}
    details = {}
    result = dict(row)
    result['manual_fields'], result['shadowed_fields'] = [], []
    for field in sorted(set(CANONICAL) | applicable | set(providers) | set(manual)):
        definition = by_name.get(field)
        sources = definition.sources if definition else []
        candidates = providers.get(field, [])
        candidates.sort(key=lambda entry: sources.index(entry['source']) if entry['source'] in sources else len(sources))
        provider = next((entry for entry in candidates if entry['value'] is not None), None)
        unit = definition.unit if definition else CANONICAL.get(field, (None, None))[1]
        is_weights = definition is not None and definition.kind == 'weights'
        value = merge_value(provider, manual.get(field), unit, manual_first=is_weights)
        if field in applicable:
            details[field] = value.model_dump()
        if field in CANONICAL:
            result[field] = value.value if effective else provider['value'] if provider else None
            result[f'manual_{field}'] = value.manual_value
            if value.origin == 'manual':
                result['manual_fields'].append(field)
            if value.shadowed:
                result['shadowed_fields'].append(field)
    result['details'] = details
    return result
