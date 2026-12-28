import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import HistoryChart from '../../src/components/HistoryChart.vue'
import InfoHint from '../../src/components/InfoHint.vue'
import InstrumentDrilldown from '../../src/components/InstrumentDrilldown.vue'
import OpenDetails from '../../src/components/OpenDetails.vue'
import { i18n } from '../../src/i18n'
import type { DetailDefinition, DetailValue } from '../../src/types'
import { openTab, stubDrilldownBackend } from '../fixtures/drilldown'
import { makeInstrument } from '../fixtures/instrument'

const closes = [{ date: '2026-08-26', close: 260, currency: 'EUR' }]

function weights(name: string, labelDe: string, labelEn: string): DetailDefinition {
  return {
    name, kind: 'weights', unit: 'percent', label_en: labelEn, label_de: labelDe,
    overridable: true, minimum: null, maximum: null, currency_required: false,
  }
}
const catalog = [weights('countries', 'Länder', 'Countries'), weights('sectors', 'Sektoren', 'Sectors')]

/** Ein Detailwert aus einer Quelle — mit den Feldern, auf die es hier ankommt. */
function fromSource(source: string, value: unknown, asOf: string | null = null): DetailValue {
  return {
    value, unit: null, currency: null, origin: 'provider', source, as_of: asOf,
    shadowed: false, manual_value: null, manual_currency: null,
  } as DetailValue
}

/** Mountet den Detailbereich; Diagramm und Felder sind Attrappen. */
async function mountDrilldown(props: InstanceType<typeof InstrumentDrilldown>['$props']) {
  const wrapper = mount(InstrumentDrilldown, {
    global: { plugins: [i18n], stubs: { OpenDetails: true, HistoryChart: true } },
    props,
  })
  await flushPromises()
  return wrapper
}

type Drilldown = Awaited<ReturnType<typeof mountDrilldown>>
const tabLabels = (wrapper: Drilldown) => wrapper.findAll('[role="tab"]').map((tab) => tab.text())
const chartProps = (wrapper: Drilldown) => wrapper.getComponent(HistoryChart).props()

let fetchMock: ReturnType<typeof stubDrilldownBackend>
const dailyCalls = () => fetchMock.mock.calls.map(([url]) => url).filter((url) => url.includes('/daily'))

beforeEach(() => {
  i18n.global.locale.value = 'de'
  fetchMock = stubDrilldownBackend(catalog, closes)
})
afterEach(() => { vi.unstubAllGlobals() })

describe('InstrumentDrilldown — Reiter', () => {
  it('öffnet mit dem Kursverlauf und bietet die Zusatzinfos daneben', async () => {
    const wrapper = await mountDrilldown({ item: makeInstrument({ details: { countries: fromSource('sample', null) } }) })

    // Länder ohne Wert bekommen keinen Reiter.
    expect(tabLabels(wrapper)).toEqual(['Kursverlauf', 'Zusatzinfos'])
    expect(wrapper.get('[role="tab"][aria-selected="true"]').text()).toBe('Kursverlauf')
    expect(wrapper.findComponent(HistoryChart).exists()).toBe(true)
    expect(wrapper.findComponent(OpenDetails).exists()).toBe(false)
  })

  it('gibt Ländern und Sektoren je einen eigenen Reiter', async () => {
    const wrapper = await mountDrilldown({ item: makeInstrument({ details: {
      countries: fromSource('sample', [{ name: 'Japan', percentage: 100 }]),
      sectors: fromSource('sample', [{ name: 'Technology', percentage: 100 }]),
    } }) })

    expect(tabLabels(wrapper)).toEqual(['Kursverlauf', 'Zusatzinfos', 'Länder', 'Sektoren'])
    await openTab(wrapper, 'Länder')
    expect(wrapper.get('.weights').text()).toContain('Japan')
    expect(wrapper.get('.weights').text()).not.toContain('Technologie')
    await openTab(wrapper, 'Sektoren')
    expect(wrapper.get('.weights').text()).toContain('Technologie')
  })

  it('kehrt zum Kursverlauf zurück, wenn der offene Reiter entfällt', async () => {
    const item = makeInstrument({ details: { countries: fromSource('sample', [{ name: 'Japan', percentage: 100 }]) } })
    const wrapper = await mountDrilldown({ item })
    await openTab(wrapper, 'Länder')

    await wrapper.setProps({ item: { ...item, details: {} } })

    expect(wrapper.get('[role="tab"][aria-selected="true"]').text()).toBe('Kursverlauf')
  })
})

describe('InstrumentDrilldown — Kursverlauf', () => {
  it('lädt zu Beginn die Schlusskurse eines Monats', async () => {
    const wrapper = await mountDrilldown({ item: makeInstrument() })

    expect(dailyCalls()).toHaveLength(1)
    expect(dailyCalls()[0]).toContain('period=1m')
    expect(chartProps(wrapper)).toMatchObject({ range: '1m', daily: closes, loading: false, error: null })
  })

  it('behält den gewählten Zeitraum beim Wechsel der Reiter', async () => {
    const wrapper = await mountDrilldown({ item: makeInstrument() })

    wrapper.getComponent(HistoryChart).vm.$emit('range-change', 'max')
    await openTab(wrapper, 'Zusatzinfos')
    await openTab(wrapper, 'Kursverlauf')

    expect(dailyCalls()).toHaveLength(2)
    expect(dailyCalls()[1]).toContain('period=max')
    expect(chartProps(wrapper).range).toBe('max')
  })

  it('lädt nach einem neuen Kurs nach, nach einer gespeicherten Kennzahl nicht', async () => {
    const item = makeInstrument()
    const wrapper = await mountDrilldown({ item })

    await wrapper.setProps({ item: { ...item, ter: 0.5 } })
    await flushPromises()
    expect(dailyCalls()).toHaveLength(1)

    await wrapper.setProps({ item: { ...item, latest_price: 322.3, latest_quote_time: '2027-01-04T10:00:00Z' } })
    await flushPromises()
    expect(dailyCalls()).toHaveLength(2)
    expect(chartProps(wrapper).instrument.latest_price).toBe(322.3)
  })

  it('nennt einen Fehlschlag am Diagramm und versucht es mit der nächsten Liste erneut', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
    const item = makeInstrument()
    const wrapper = await mountDrilldown({ item })
    expect(chartProps(wrapper).error).toContain('Tageshistorie konnte nicht geladen werden')

    stubDrilldownBackend(catalog, closes)
    await wrapper.setProps({ item: { ...item } })
    await flushPromises()

    expect(chartProps(wrapper)).toMatchObject({ error: null, daily: closes })
  })
})

describe('InstrumentDrilldown — Zusatzinfos', () => {
  async function mountInfo(props: InstanceType<typeof InstrumentDrilldown>['$props'], label = 'Zusatzinfos') {
    const wrapper = await mountDrilldown(props)
    await openTab(wrapper, label)
    return wrapper
  }

  it('nennt nur Quellen der tatsächlich gelieferten Detailwerte', async () => {
    const wrapper = await mountInfo({ item: makeInstrument({ source: 'risk-demo', details: {
      ter: fromSource('yaml-file', 0.2),
      provider: { ...fromSource('ignored', 'Test'), origin: 'manual', source: null, manual_value: 'Test' },
    } }) })

    expect(wrapper.get('.drilldown__source').text()).toContain('yaml-file')
    expect(wrapper.get('.drilldown__source').text()).not.toContain('risk-demo')
  })

  it('zeigt die Herkunft der Details nicht unter dem Kursverlauf', async () => {
    const wrapper = await mountDrilldown({ item: makeInstrument({ details: { ter: fromSource('yaml-file', 0.2) } }) })

    expect(wrapper.find('.drilldown__source').exists()).toBe(false)
  })

  it.each([
    ['de', 'Zusatzinfos', 'berechnet aus Tageskursen', 'Stand der Quelle: 01.10.2026'],
    ['en', 'Details', 'calculated from daily closes', 'Source as of: Oct 1, 2026'],
  ])('benennt die berechnete Volatilität verständlich und mit Stand (%s)', async (locale, tab, source, asOf) => {
    i18n.global.locale.value = locale as 'de' | 'en'
    const wrapper = await mountInfo({ item: makeInstrument({ type: 'stock', meta_fetched_at: null, details: {
      volatility: fromSource('calculated', 26.11, '2026-10-01'),
    } }) }, tab)

    expect(wrapper.get('.drilldown__source .mono').text()).toBe(source)
    expect(wrapper.get('.drilldown__source').text()).toContain(asOf)
  })

  /*
   * Die Erklärung bleibt immer erreichbar, steht aber nicht dauerhaft im Text:
   * Sie beantwortet eine Frage, die man einmal hat und danach nicht mehr. Sie
   * sitzt im Hinweis hinter „Stand der Quelle" — die Bauform, die ux-standards
   * unter „Erklärungen in der App" dafür vorsieht.
   */
  it('hält die allgemeine Erklärung im Hinweis statt im Dauertext', async () => {
    const wrapper = await mountInfo({ item: makeInstrument({ details: { ter: fromSource('justetf', 0.2) } }) })

    expect(wrapper.getComponent(InfoHint).props('text')).toBe(i18n.global.t('drilldown.explain'))
    expect(wrapper.text()).not.toContain(i18n.global.t('drilldown.explain'))
    // `(i)` statt `?`: Der Satz ordnet den ganzen Detailbereich ein, er grenzt keinen Begriff ab.
    expect(wrapper.getComponent(InfoHint).props('icon')).toBe('info')
  })

  it('zeigt den Zeitpunkt der letzten Metadaten-Abfrage', async () => {
    const wrapper = await mountInfo({ item: makeInstrument({ meta_fetched_at: '2026-08-16T10:00:00Z' }) })

    expect(wrapper.text()).toContain(i18n.global.t('drilldown.fetchedAt'))
  })

  /*
   * Der Hinweis hängt am Zeitstempel — den gibt es aber nicht immer. Er darf
   * deshalb nicht mit der Zeile verschwinden: Gerade wer einen leeren
   * Detailbereich vor sich hat, will wissen, woher hier etwas kommen soll.
   */
  it('behält den Hinweis, auch wenn es keinen Zeitstempel gibt', async () => {
    const wrapper = await mountInfo({ item: makeInstrument({ meta_fetched_at: null, details: {} }) })

    expect(wrapper.text()).not.toContain(i18n.global.t('drilldown.fetchedAt'))
    expect(wrapper.getComponent(InfoHint).props('text')).toBe(i18n.global.t('drilldown.explain'))
  })

  // Ohne Quellenwert bleibt die Zeile weg — eine Beschriftung ohne Wert erklärt nichts.
  it('lässt die Quellenzeile weg, wenn keine Quelle etwas geliefert hat', async () => {
    const wrapper = await mountInfo({ item: makeInstrument({ details: {} }) })

    expect(wrapper.text()).not.toContain(i18n.global.t('drilldown.source'))
  })

  it('reicht ein commit-Ereignis der Felder unverändert nach oben durch', async () => {
    const wrapper = await mountInfo({ item: makeInstrument() })

    wrapper.getComponent(OpenDetails).vm.$emit('commit', { provider: 'Vanguard' })

    expect(wrapper.emitted('commit')?.[0]?.[0]).toEqual({ provider: 'Vanguard' })
  })

  it('reicht Vorschläge, Sperre und nur die Einzelfelder an die Felder durch', async () => {
    const fieldOptions = { provider: ['Vanguard', 'iShares'] }
    const wrapper = await mountInfo({ item: makeInstrument(), busy: true, fieldOptions })

    expect(wrapper.getComponent(OpenDetails).props()).toMatchObject({ fieldOptions, busy: true, definitions: [] })
  })
})
