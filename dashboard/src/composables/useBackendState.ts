import { useBackendHealth, type BackendHealth } from '@mmit/ux-foundation'
import { ref, watch, type Ref } from 'vue'

import { apiClient } from '../api/client'

interface HealthResponse {
  status: string
  version: string
}

const CHECK_INTERVAL_MS = 15_000

/**
 * Erreichbarkeit des eigenen Backends über `/health`.
 *
 * Takt, Timeout und Pause bei verborgenem Tab bringt `useBackendHealth` mit.
 * Eine Antwort, die nicht `ok` meldet, gilt als Ausfall: `/health` kennt keinen
 * Zwischenzustand, dort antwortet dann etwas anderes als StockInfo.
 */
export function useBackendState(): BackendHealth {
  return useBackendHealth({
    intervalMs: CHECK_INTERVAL_MS,
    // Kein wachsender Abstand: Nach einem Neustart soll die Übersicht bald
    // wieder da sein, und eine Anfrage alle 15 s belastet das Backend nicht.
    maxIntervalMs: CHECK_INTERVAL_MS,
    check: async (signal) => {
      const health = await apiClient.get<HealthResponse>('/health', signal)
      if (health.status !== 'ok') throw new Error(`/health meldet ${health.status}`)
      return { version: health.version }
    },
  })
}

/**
 * Ob ein Fehler eine eigene Meldung braucht — oder nur die Folge eines
 * Ausfalls ist, den schon die Ausfallmeldung nennt.
 *
 * Ein gescheiterter Abruf sagt nicht, woran er lag; vor einem Proxy sieht ein
 * Ausfall sogar wie eine Antwort aus. Deshalb fragt jeder neue Fehler zuerst
 * das Backend. Die Entscheidung bleibt nach der Erholung bestehen, sonst
 * erschiene der alte Fehler nachträglich.
 *
 * @param error - Meldung eines Abrufs, `null` ohne Fehler.
 * @param health - Zustand des Backends.
 * @param onOutage - Läuft, wenn der Fehler an einem Ausfall liegt, der schon
 *   vorher bekannt war; dessen Meldung kann inzwischen geschlossen sein.
 */
export function useOwnFailure(
  error: Ref<string | null>,
  health: BackendHealth,
  onOutage?: () => void,
): Ref<boolean> {
  const own = ref(false)
  watch(error, async (message) => {
    own.value = false
    if (message === null) return
    const known = health.state.value === 'offline'
    const state = await health.checkNow()
    // Inzwischen kann ein neuer Abruf laufen oder gelungen sein.
    if (error.value !== message) return
    if (state !== 'offline') own.value = true
    else if (known) onOutage?.()
  })
  return own
}
