import type { Ref } from 'vue'

import { apiClient } from '../api/client'
import { instrumentPath } from '../api/paths'
import type { DailyPoint, InstrumentRef, RangeKey } from '../types'
import { useRequest } from './useRequest'

/** Lädt echte Tages-Schlusskurse (EOD) über einen Zeitraum (inkrementell gecacht). */
export function useDaily(): {
  daily: Ref<DailyPoint[]>
  loading: Ref<boolean>
  error: Ref<string | null>
  load: (item: InstrumentRef, period: RangeKey) => Promise<void>
} {
  // Die Meldung nennt **Kategorie und Grund**: Das Backend nennt hier eine
  // Kennung, und „konnte nicht geladen werden" allein verschwiege, ob es die
  // Reihe nicht gibt oder eine Quelle gestört war.
  const { data, loading, error, run } = useRequest<DailyPoint[], [InstrumentRef, RangeKey]>({
    initial: [],
    request: (item, period) =>
      apiClient.get<DailyPoint[]>(instrumentPath('/quote', item, `/daily?period=${period}`)),
    failure: 'errors.daily',
    logTag: 'useDaily.load',
    latestOnly: true,
    // Sonst stünde die Linie des vorigen Zeitraums unter dem neu gewählten.
    clearOnError: true,
  })
  return { daily: data, loading, error, load: run }
}
