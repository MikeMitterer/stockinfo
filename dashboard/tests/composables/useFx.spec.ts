import { afterEach, describe, expect, it, vi } from 'vitest'

import { apiClient } from '../../src/api/client'
import { useFx } from '../../src/composables/useFx'
import type { FxRate } from '../../src/types'
import { deferred } from '../fixtures/deferred'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('useFx', () => {
  it('holt den Kurs', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ base: 'EUR', quote: 'USD', rate: 1.15, quote_time: 't', source: 'yfinance', cached: false, stale: false, fetched_at: 't' }),
      { status: 200 },
    )))
    const { result, convert } = useFx()
    await convert('EUR', 'USD')
    expect(result.value?.rate).toBe(1.15)
  })

  it('setzt error bei Fehlschlag', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('boom', { status: 502 })))
    const { error, convert } = useFx()
    await convert('EUR', 'XXX')
    expect(error.value).not.toBeNull()
  })

  it('verwirft eine späte Antwort, wenn schon neu umgerechnet wurde', async () => {
    const slow = deferred<FxRate>()
    const fast = deferred<FxRate>()
    vi.spyOn(apiClient, 'get').mockReturnValueOnce(slow.promise).mockReturnValueOnce(fast.promise)
    const { result, convert } = useFx()

    const first = convert('EUR', 'USD')
    const second = convert('EUR', 'CHF')
    fast.resolve({ base: 'EUR', quote: 'CHF' } as FxRate)
    await second
    slow.resolve({ base: 'EUR', quote: 'USD' } as FxRate)
    await first

    expect(result.value?.quote).toBe('CHF')
  })

  it('zeigt während der Abfrage kein altes Ergebnis', async () => {
    const pending = deferred<FxRate>()
    vi.spyOn(apiClient, 'get')
      .mockResolvedValueOnce({ base: 'EUR', quote: 'USD' } as FxRate)
      .mockReturnValueOnce(pending.promise)
    const { result, loading, convert } = useFx()
    await convert('EUR', 'USD')

    const running = convert('EUR', 'CHF')

    expect(result.value).toBeNull()
    expect(loading.value).toBe(true)
    pending.resolve({ base: 'EUR', quote: 'CHF' } as FxRate)
    await running
  })
})
