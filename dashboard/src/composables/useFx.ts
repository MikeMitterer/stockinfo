import type { Ref } from 'vue'

import { apiClient } from '../api/client'
import { fxPath } from '../api/paths'
import type { FxRate } from '../types'
import { useRequest } from './useRequest'

/** Holt einen Wechselkurs (1 base = rate quote). */
export function useFx(): {
  result: Ref<FxRate | null>
  loading: Ref<boolean>
  error: Ref<string | null>
  convert: (base: string, quote: string) => Promise<void>
} {
  const { data: result, loading, error, run, reset } = useRequest<FxRate | null, [string, string]>({
    initial: null,
    request: (base, quote) => apiClient.get<FxRate>(fxPath(base, quote)),
    failure: 'errors.fx',
    logTag: 'useFx.convert',
    latestOnly: true,
  })

  async function convert(base: string, quote: string): Promise<void> {
    // Das alte Ergebnis stünde sonst neben dem neu gewählten Paar.
    reset()
    await run(base, quote)
  }

  return { result, loading, error, convert }
}
