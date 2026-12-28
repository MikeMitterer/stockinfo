import { i18n } from '../i18n'
import type { InstrumentSummary } from '../types'
import { instrumentGroupLabel } from './instrumentTypes'

/** Alle Papiere einer Gattung; `type` ist `null` für Papiere ohne Gattung. */
export interface InstrumentGroup {
  type: string | null
  items: InstrumentSummary[]
}

/** Reihenfolge der Gruppen ohne Sortierung nach Typ. */
const TYPE_ORDER = ['stock', 'etf', 'fund', 'bond', 'etc', 'crypto', 'index']

/** Rang einer Gattung; was nur ein Plugin kennt, folgt nach den Gattungen des Core. */
function typeRank(type: string): number {
  const index = TYPE_ORDER.indexOf(type)
  return index === -1 ? TYPE_ORDER.length : index
}

/**
 * Gliedert Papiere nach Gattung; ihre Reihenfolge je Gruppe bleibt erhalten.
 *
 * Eine Sortierung nach Typ hat innerhalb einer Gruppe nichts zu ordnen. Sie
 * ordnet deshalb die Gruppen selbst, nach ihrem Namen in der Oberfläche.
 * Papiere ohne Gattung stehen immer am Ende.
 *
 * @param items - Papiere in der gewünschten Reihenfolge.
 * @param typeDirection - Richtung der Sortierung nach Typ, sonst `null`.
 */
export function groupInstruments(
  items: InstrumentSummary[],
  typeDirection: 'asc' | 'desc' | null = null,
): InstrumentGroup[] {
  const byType = new Map<string | null, InstrumentSummary[]>()
  for (const item of items) {
    const type = item.type || null
    byType.set(type, [...(byType.get(type) ?? []), item])
  }

  const compareLabels = (a: string, b: string) =>
    instrumentGroupLabel(a).localeCompare(instrumentGroupLabel(b), i18n.global.locale.value)

  return [...byType]
    .map(([type, grouped]) => ({ type, items: grouped }))
    .sort((a, b) => {
      if (a.type === null) return 1
      if (b.type === null) return -1
      if (typeDirection) return compareLabels(a.type, b.type) * (typeDirection === 'asc' ? 1 : -1)
      return typeRank(a.type) - typeRank(b.type) || compareLabels(a.type, b.type)
    })
}
