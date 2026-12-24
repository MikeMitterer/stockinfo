import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { UxNotificationProvider } from '@mmit/ux-foundation'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { h } from 'vue'

import { apiClient } from '../../src/api/client'
import AppDashboard from '../../src/components/AppDashboard.vue'
import InstrumentsTable from '../../src/components/InstrumentsTable.vue'
import Toolbar from '../../src/components/Toolbar.vue'
import { i18n } from '../../src/i18n'
import type { IntakeConfirmation } from '../../src/types'
import { makeInstrument } from '../fixtures/instrument'

/*
 * Die Rückfragen des Dashboards, geprüft bis zum API-Aufruf: Was zählt, ist,
 * dass vor der Bestätigung nichts hinausgeht. Den Fokus auf „Abbrechen“ und
 * das Aussehen prüfen W2 und W8 in `e2e/visual-check.mjs`.
 */
const DECISION: IntakeConfirmation = {
  status: 'confirmation_required', name: 'Vanguard', exchange: 'NYSE Arca', currency: 'CHF',
  identity: { kind: 'listed', ticker: 'VTI', mic: 'ARCX', isin: 'US9229087690' },
  preferred: { mic: 'XETR', name: 'Xetra', currency: 'EUR' },
}

let wrapper: VueWrapper | null = null

async function mountDashboard(): Promise<VueWrapper> {
  // Naive hängt Dialoge an den `body`; ohne `attachTo` erreicht sie kein Ereignis.
  wrapper = mount({ render: () => h(UxNotificationProvider, null, { default: () => h(AppDashboard) }) }, {
    attachTo: document.body,
    global: {
      plugins: [i18n],
      stubs: { AppHeader: true, InstrumentsTable: true, StatusBar: true, Toolbar: true },
    },
  })
  await flushPromises()
  return wrapper
}

/** Der sichtbare Dialog; ohne echte Übergänge blendet Naive ihn nur aus, statt ihn zu entfernen. */
function dialog(): HTMLElement | null {
  return [...document.querySelectorAll<HTMLElement>('[role=dialog]')]
    .find((element) => element.style.display !== 'none') ?? null
}

async function press(name: string): Promise<void> {
  const button = [...(dialog()?.querySelectorAll('button') ?? [])]
    .find((candidate) => candidate.textContent?.trim() === name)
  if (!button) throw new Error(`Kein Knopf „${name}“ im Dialog`)
  button.click()
  await flushPromises()
}

async function pressEscape(): Promise<void> {
  // Naive prüft `code`, nicht `key` — im Browser stehen beide, hier nicht.
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true }))
  await flushPromises()
}

async function clickMask(): Promise<void> {
  document.querySelector('.n-modal-mask')?.dispatchEvent(new MouseEvent('click', { bubbles: true }))
  await flushPromises()
}

beforeEach(() => {
  i18n.global.locale.value = 'de'
  // Nur die Liste antwortet; Status, Börsen und Quellen bleiben hier offen.
  vi.spyOn(apiClient, 'get').mockImplementation((path) =>
    path === '/instruments' ? Promise.resolve([]) : new Promise(() => {}))
})

afterEach(() => {
  wrapper?.unmount()
  wrapper = null
  document.body.innerHTML = ''
  vi.restoreAllMocks()
})

describe('Rückfrage vor dem Löschen', () => {
  async function askRemoval(historyCount = 8) {
    const del = vi.spyOn(apiClient, 'del').mockResolvedValue(undefined)
    const dashboard = await mountDashboard()
    const item = makeInstrument({ name: 'iShares Core MSCI World', symbol: 'EUNL.DE', history_count: historyCount })
    dashboard.getComponent(InstrumentsTable).vm.$emit('remove', item)
    await flushPromises()
    return del
  }

  it.each([
    [0, 'Keine Kurspunkte gespeichert.'],
    [1, '1 Kurspunkt geht verloren.'],
    [8, '8 Kurspunkte gehen verloren.'],
  ])('nennt Papier und Verlust bei %i Kurspunkten', async (historyCount, loss) => {
    await askRemoval(historyCount)

    for (const text of ['Asset löschen?', 'iShares Core MSCI World', 'EUNL.DE', loss, 'nicht rückgängig']) {
      expect(dialog()?.textContent).toContain(text)
    }
  })

  it('löscht erst nach „Löschen“', async () => {
    const del = await askRemoval()
    expect(del).not.toHaveBeenCalled()

    await press('Löschen')
    expect(del).toHaveBeenCalledTimes(1)
  })

  it.each([
    ['Abbrechen', () => press('Abbrechen')],
    ['Escape', pressEscape],
    ['Klick daneben', clickMask],
  ])('bricht mit %s ab und fragt beim nächsten Mal wieder', async (_name, cancel) => {
    const del = await askRemoval()
    await cancel()
    expect(dialog()).toBeNull()
    expect(del).not.toHaveBeenCalled()

    wrapper?.getComponent(InstrumentsTable).vm.$emit('remove', makeInstrument({ name: 'Apple Inc.' }))
    await flushPromises()
    expect(dialog()?.textContent).toContain('Apple Inc.')
  })
})

describe('Rückfrage vor einer anderen Börse', () => {
  async function askExchange() {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue(DECISION)
    const dashboard = await mountDashboard()
    dashboard.getComponent(Toolbar).vm.$emit('add', 'vti.arcx')
    await flushPromises()
    return post
  }

  it.each([['de', 'Übernehmen'], ['en', 'Accept']] as const)('nennt Eingabe und beide Börsen auf %s', async (locale, accept) => {
    i18n.global.locale.value = locale
    await askExchange()

    const emphasized = [...(dialog()?.querySelectorAll('strong') ?? [])].map((element) => element.textContent)
    expect(emphasized).toEqual(['vti.arcx', 'Xetra', 'NYSE Arca', 'CHF'])
    expect(dialog()?.textContent).toContain(accept)
  })

  it('nimmt mit „Übernehmen“ genau das gezeigte Papier auf und schließt', async () => {
    const post = await askExchange()
    post.mockResolvedValue(makeInstrument())
    await press('Übernehmen')

    expect(post).toHaveBeenLastCalledWith('/instruments/intake', expect.objectContaining({ confirmed_listing: DECISION.identity }))
    expect(dialog()).toBeNull()
  })

  it.each([
    ['Abbrechen', () => press('Abbrechen')],
    ['Escape', pressEscape],
    ['Klick daneben', clickMask],
  ])('bricht mit %s ab, während des Speicherns aber nicht', async (_name, cancel) => {
    const post = await askExchange()
    let finish: (value: unknown) => void = () => {}
    post.mockReturnValue(new Promise((resolve) => { finish = resolve }))
    await press('Übernehmen')
    await cancel()
    expect(dialog()?.textContent).toContain('NYSE Arca')

    // Die Quelle fragt erneut: Jetzt läuft nichts mehr, Abbrechen gilt wieder.
    finish(DECISION)
    await flushPromises()
    await cancel()
    expect(dialog()).toBeNull()
    expect(post).toHaveBeenCalledTimes(2)
  })
})
