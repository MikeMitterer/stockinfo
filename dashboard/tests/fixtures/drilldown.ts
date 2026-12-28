import { flushPromises, type VueWrapper } from '@vue/test-utils'
import { vi } from 'vitest'

import type { DailyPoint, DetailDefinition } from '../../src/types'

/** Beantwortet, was der Detailbereich abruft: Feldkatalog und Tagesschlusskurse. */
export function stubDrilldownBackend(definitions: DetailDefinition[] = [], daily: DailyPoint[] = []) {
  const fetchMock = vi.fn((input: string) => Promise.resolve(new Response(
    JSON.stringify(input.includes('/daily') ? daily : { details: definitions }),
  )))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

/** Wechselt im Detailbereich auf den Reiter mit dieser Beschriftung. */
export async function openTab(wrapper: VueWrapper, label: string): Promise<void> {
  await flushPromises()
  const tab = wrapper.findAll('[role="tab"]').find((item) => item.text() === label)
  if (!tab) throw new Error(`Reiter „${label}“ fehlt`)
  await tab.trigger('click')
  await flushPromises()
}
