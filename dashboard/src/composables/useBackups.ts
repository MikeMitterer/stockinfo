import { computed, type Ref } from 'vue'

import { apiClient } from '../api/client'
import { backupRestorePath } from '../api/paths'
import type { BackupList } from '../types'
import { useRequest } from './useRequest'

/**
 * Die Sicherungen einer Instanz — laden, anlegen, wiederherstellen.
 *
 * **Nach einem Erfolg wird neu geladen, nach einem Fehlschlag nicht.** Beides
 * ändert den Serverzustand, und ein fortgeschriebener Eigenstand zeigte danach
 * etwas anderes als die Instanz; ein Nachladen im Fehlerfall löschte dagegen
 * die Meldung, für die der Aufruf gerade gescheitert ist.
 */
export function useBackups(): {
  data: Ref<BackupList | null>
  loading: Ref<boolean>
  error: Ref<string | null>
  load: () => Promise<void>
  create: () => Promise<void>
  restore: (name: string, force: boolean) => Promise<boolean>
} {
  const list = useRequest<BackupList | null>({
    initial: null,
    request: () => apiClient.get<BackupList>('/backups'),
    failure: 'errors.backupsLoad',
    logTag: 'useBackups.load',
    latestOnly: true,
  })
  const creation = useRequest<unknown>({
    initial: null,
    request: () => apiClient.post<unknown>('/backups'),
    failure: 'errors.backupCreate',
    logTag: 'useBackups.create',
  })
  const restoration = useRequest<unknown, [string, boolean]>({
    initial: null,
    request: (name, force) => apiClient.post<unknown>(backupRestorePath(name, force)),
    failure: 'errors.backupRestore',
    logTag: 'useBackups.restore',
  })
  const requests = [list, creation, restoration]

  // Die Ansicht zeigt einen Zustand und eine Meldung, egal welcher Vorgang läuft.
  const loading = computed(() => requests.some((request) => request.loading.value))
  const error = computed(() => requests.map((request) => request.error.value).find(Boolean) ?? null)

  /** Startet einen Vorgang; die Meldung des vorigen gilt ab hier nicht mehr. */
  async function start(action: () => Promise<void>): Promise<void> {
    for (const request of requests) request.error.value = null
    await action()
  }

  async function load(): Promise<void> {
    await start(list.run)
  }

  async function create(): Promise<void> {
    await start(creation.run)
    if (creation.error.value === null) await load()
  }

  /**
   * Merkt eine Sicherung zum Einspielen vor.
   *
   * @param name Der Dateiname aus der Liste.
   * @param force Eine abweichende Quellenlage übergehen — das entscheidet der
   *   Benutzer ausdrücklich im Dialog.
   * @returns Ob die Absicht angenommen wurde.
   */
  async function restore(name: string, force: boolean): Promise<boolean> {
    await start(() => restoration.run(name, force))
    if (restoration.error.value !== null) return false
    await load()
    return true
  }

  return { data: list.data, loading, error, load, create, restore }
}
