import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { UxNotificationProvider } from '@mmit/ux-foundation'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { h } from 'vue'

import AppDashboard from '../../src/components/AppDashboard.vue'
import AppHeader from '../../src/components/AppHeader.vue'
import InstrumentsTable from '../../src/components/InstrumentsTable.vue'
import StatusBar from '../../src/components/StatusBar.vue'
import { i18n } from '../../src/i18n'
import { makeInstrument } from '../fixtures/instrument'

/*
 * Ausfall und Erholung des Backends, wie sie im Dashboard ankommen. Ersetzt
 * wird nur `fetch`; der Weg mit echtem Stopp und Neustart ist W19 in
 * `e2e/visual-check.mjs`.
 */
const OUTAGE = 'StockInfo antwortet nicht'

let wrapper: VueWrapper
let reachable: boolean
let instruments: unknown[]

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status })
}

/** Das Backend: antwortet, solange `reachable` gilt; Aktualisieren lehnt es immer ab. */
async function backend(input: string): Promise<Response> {
  if (!reachable) throw new TypeError('Failed to fetch')
  if (input.endsWith('/health')) return json({ status: 'ok', version: '1.9.0' })
  if (input.endsWith('/instruments')) return json(instruments)
  if (input.endsWith('/refresh')) return json({ code: 'unbekannt' }, 400)
  return new Promise(() => {})
}

async function mountDashboard(): Promise<void> {
  wrapper = mount({ render: () => h(UxNotificationProvider, null, { default: () => h(AppDashboard) }) }, {
    attachTo: document.body,
    global: {
      plugins: [i18n],
      stubs: { AppHeader: true, InstrumentsTable: true, StatusBar: true, Toolbar: true, HistoryChart: true },
    },
  })
  await flushPromises()
}

function toasts(): string[] {
  return [...document.querySelectorAll('.n-notification')].map((element) => element.textContent ?? '')
}

async function refreshAll(): Promise<void> {
  wrapper.getComponent(AppHeader).vm.$emit('refresh')
  await flushPromises()
}

async function recheck(): Promise<void> {
  const button = [...document.querySelectorAll<HTMLButtonElement>('.n-notification button')]
    .find((candidate) => candidate.textContent === 'Erneut prüfen')
  if (!button) throw new Error('Kein Knopf „Erneut prüfen“')
  button.click()
  await flushPromises()
}

beforeEach(() => {
  i18n.global.locale.value = 'de'
  reachable = true
  instruments = []
  vi.stubGlobal('fetch', vi.fn(backend))
})

afterEach(() => {
  wrapper.unmount()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

describe('Ausfall des Backends', () => {
  it('erscheint einmal, auch wenn mehrere Abrufe daran scheitern', async () => {
    await mountDashboard()
    expect(toasts()).toEqual([])

    reachable = false
    wrapper.getComponent(InstrumentsTable).vm.$emit('select', makeInstrument())
    await refreshAll()

    expect(toasts()).toHaveLength(1)
    expect(toasts()[0]).toContain(OUTAGE)
    expect(wrapper.getComponent(StatusBar).props()).toMatchObject({ state: 'offline', version: '' })
  })

  it('bleibt nach „Erneut prüfen“ stehen, solange nichts antwortet', async () => {
    reachable = false
    await mountDashboard()
    await recheck()

    expect(toasts()).toHaveLength(1)
  })

  it('erscheint nach dem Schließen wieder, sobald eine Änderung scheitert — nicht bei einem Abruf', async () => {
    reachable = false
    await mountDashboard()
    const table = wrapper.getComponent(InstrumentsTable)
    const closed = async () => {
      document.querySelector<HTMLElement>('.n-notification .n-base-close')?.click()
      await vi.waitFor(() => expect(toasts()).toEqual([]))
    }
    await closed()

    table.vm.$emit('select', makeInstrument())
    await flushPromises()
    expect(toasts()).toEqual([])

    const changes: [string, unknown][] = [
      ['override', { item: makeInstrument(), patch: { ter: 0.2 } }],
      ['set-isin', { symbol: 'APC.DE', isin: 'US0378331005' }],
      ['refresh', makeInstrument()],
    ]
    for (const [event, payload] of changes) {
      table.vm.$emit(event, payload)
      await flushPromises()
      expect(toasts(), event).toHaveLength(1)
      expect(toasts()[0]).toContain(OUTAGE)
      await closed()
    }
    await refreshAll()
    expect(toasts()).toHaveLength(1)
  })

  it('verschwindet mit der Erholung, und die Übersicht lädt neu', async () => {
    reachable = false
    await mountDashboard()
    await refreshAll()
    expect(wrapper.getComponent(InstrumentsTable).props('instruments')).toEqual([])

    reachable = true
    instruments = [makeInstrument()]
    await recheck()

    // Auch der gescheiterte Abruf von vorhin meldet sich nicht nachträglich.
    await vi.waitFor(() => expect(toasts()).toEqual([]))
    expect(wrapper.getComponent(InstrumentsTable).props('instruments')).toHaveLength(1)
    expect(wrapper.getComponent(StatusBar).props()).toMatchObject({ state: 'online', version: '1.9.0' })
  })

  it('verdeckt keinen Fehler, den ein laufendes Backend meldet', async () => {
    await mountDashboard()
    await refreshAll()

    expect(toasts()).toHaveLength(1)
    expect(toasts()[0]).toContain('Refresh fehlgeschlagen')
  })
})
