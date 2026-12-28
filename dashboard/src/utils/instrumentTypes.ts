import { i18n } from '../i18n'

/**
 * Die Gattung eines Papiers in der Sprache der Oberfläche.
 *
 * Die Gattungen des Core stehen im Katalog unter `instrumentTypes`. Eine
 * Gattung, die nur ein Plugin meldet, hat dort keinen Eintrag; sie erscheint
 * unverändert, weil die Kennung selbst lesbar ist (etwa `warrant`) — ein
 * Katalogschlüssel wäre es nicht.
 *
 * @param type - Gattung, wie das Backend sie liefert.
 */
export function instrumentTypeLabel(type: string): string {
  return catalogLabel('instrumentTypes', type)
}

/** Name der Gruppe einer Gattung in der Übersicht, etwa „Aktien“; ohne Gattung „Ohne Typ“. */
export function instrumentGroupLabel(type: string | null): string {
  return type ? catalogLabel('instrumentGroups', type) : i18n.global.t('table.groupUntyped')
}

function catalogLabel(section: 'instrumentTypes' | 'instrumentGroups', type: string): string {
  const key = `${section}.${type}`
  return i18n.global.te(key) ? i18n.global.t(key) : type
}
