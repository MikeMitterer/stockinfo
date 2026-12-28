import { ref } from 'vue'
import { safeStorage } from '@mmit/ux-foundation'

const STORAGE_KEY = 'stockinfo-collapsed-groups'

type GroupType = string | null

/** Liest die eingeklappten Gruppen; was nicht passt, gilt als nicht gespeichert. */
function readStored(): Set<GroupType> {
  const raw = safeStorage.read(STORAGE_KEY)
  if (!raw) return new Set()
  try {
    const saved: unknown = JSON.parse(raw)
    if (!Array.isArray(saved)) return new Set()
    return new Set(saved.filter((type) => type === null || typeof type === 'string'))
  } catch {
    return new Set()
  }
}

// Modul-Level-Singleton: Die Tabelle klappt ein, die Aufnahme eines Papiers
// klappt seine Gruppe wieder auf.
const collapsed = ref<Set<GroupType>>(readStored())

function store(types: Iterable<GroupType>): void {
  collapsed.value = new Set(types)
  safeStorage.write(STORAGE_KEY, JSON.stringify([...collapsed.value]))
}

/** Eingeklappte Gruppen der Übersicht, im Browser gemerkt. */
export function useCollapsedGroups() {
  const isCollapsed = (type: GroupType): boolean => collapsed.value.has(type)

  /** Klappt alle genannten Gruppen ein. */
  const collapseAll = (types: GroupType[]): void => store(types)

  const expandAll = (): void => store([])

  const expand = (type: GroupType): void =>
    store([...collapsed.value].filter((entry) => entry !== type))

  const toggle = (type: GroupType): void =>
    isCollapsed(type) ? expand(type) : store([...collapsed.value, type])

  return { isCollapsed, collapseAll, expandAll, expand, toggle }
}
