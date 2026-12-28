import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { UxLineChart } from '@mmit/ux-foundation/charts'

import HistoryChart from '../../src/components/HistoryChart.vue'
import { i18n } from '../../src/i18n'
import type { DailyPoint, InstrumentSummary, RangeKey } from '../../src/types'
import { makeInstrument } from '../fixtures/instrument'

/*
 * In jsdom gibt es kein Canvas, chart.js zeichnet hier also nicht. Geprüft
 * wird, was das Diagramm bekommt und beschriftet; das Bild prüft W5 in
 * `e2e/visual-check.mjs`.
 */
vi.mock('chart.js', async (importOriginal) => {
  class Chart {
    static register = vi.fn()
    update = vi.fn()
    destroy = vi.fn()
  }
  return { ...(await importOriginal<typeof import('chart.js')>()), Chart }
})

const DAY = Date.parse('2026-08-27')

function close(date: string, value: number, currency = 'EUR'): DailyPoint {
  return { date, close: value, currency }
}

function mountChart(props: {
  instrument?: Partial<InstrumentSummary>
  daily?: DailyPoint[]
  range?: RangeKey
  loading?: boolean
  error?: string | null
} = {}) {
  const { instrument, ...rest } = props
  return mount(HistoryChart, {
    props: {
      instrument: makeInstrument({
        symbol: 'EUNL.DE',
        name: 'iShares Core MSCI World',
        latest_price: 105,
        latest_quote_time: '2026-08-27T15:30:00+00:00',
        ...instrument,
      }),
      daily: [close('2026-08-25', 100), close('2026-08-26', 104), close('2026-08-27', 102.34)],
      range: '1m' as RangeKey,
      loading: false,
      error: null,
      ...rest,
    },
    global: { plugins: [i18n] },
  })
}

beforeEach(() => {
  i18n.global.locale.value = 'de'
})

describe('HistoryChart', () => {
  it.each([
    ['de', '+2,34 %', '27.08.', '27.08.2026', '1.234,50 EUR (+1.134,50 % ggü. Start)', 'Kursverlauf EUNL.DE, 1M: +2,34 %'],
    ['en', '+2.34 %', '08/27', '08/27/2026', '1,234.50 EUR (+1,134.50 % vs. start)', 'Price history EUNL.DE, 1M: +2.34 %'],
  ] as const)('beschriftet Kurs, Datum und Veränderung in %s', (locale, change, axis, tooltip, price, label) => {
    i18n.global.locale.value = locale
    const wrapper = mountChart()
    const chart = wrapper.getComponent(UxLineChart).props()

    expect(wrapper.get('.period-change').text()).toContain(`▲ ${change}`)
    expect(chart.formatDate(DAY, 'axis')).toBe(axis)
    expect(chart.formatDate(DAY, 'tooltip')).toBe(tooltip)
    expect(chart.formatValue(1234.5)).toBe(price)
    expect(chart.chartLabel).toBe(label)
  })

  it('nennt im Kopf den Kurs und die Veränderung zum Schlusskurs vor dem Kurstag', () => {
    const wrapper = mountChart()

    expect(wrapper.get('.price').text()).toBe('105,00 EUR')
    // Gegen den 26.08., nicht gegen den Schlusskurs desselben Tages.
    expect(wrapper.get('.day-change').text()).toBe('▲ +0,96 % seit 26.08.')
  })

  it.each([
    ['es keinen früheren Schlusskurs gibt', { daily: [close('2026-08-27', 102.34)] }],
    ['der Schlusskurs in einer anderen Währung steht', { daily: [close('2026-08-26', 104, 'USD')] }],
    ['der Kurs keinen Zeitpunkt hat', { instrument: { latest_quote_time: null } }],
  ])('nennt keine Veränderung, wenn %s', (_, props) => {
    const wrapper = mountChart(props)

    expect(wrapper.get('.price').text()).toBe('105,00 EUR')
    expect(wrapper.find('.day-change').exists()).toBe(false)
  })

  it('zeichnet eine Achse und den Startwert als gestrichelte Linie', () => {
    const chart = mountChart().getComponent(UxLineChart).props()

    expect(chart.percentAxis).toBe(false)
    expect(chart.legend).toBe(false)
    expect(chart.lines.map((line) => [line.emphasis, line.points.map((point) => point.y)])).toEqual([
      [undefined, [100, 104, 102.34]],
      ['dashed', [100, 100]],
    ])
  })

  it('zieht die Kurslinie gerade und markiert nur ihren letzten Punkt', () => {
    const { lines } = mountChart().getComponent(UxLineChart).props()

    expect(lines.map((line) => [line.id, line.straight ?? false, line.markLast ?? false])).toEqual([
      ['price', true, true],
      ['start', false, false],
    ])
  })

  it('nennt an der Achse das Jahr, sobald die Reihe über mehr als ein Jahr reicht', () => {
    const chart = mountChart({ range: 'max', daily: [close('2019-01-02', 50), close('2026-08-27', 102.34)] })
      .getComponent(UxLineChart).props()

    expect(chart.formatDate(DAY, 'axis')).toBe('08/2026')
    expect(chart.formatDate(DAY, 'tooltip')).toBe('27.08.2026')
  })

  it.each([
    [1.151, '1,151'],
    [1.154, '1,154'],
    [277.4, '277,40'],
    [100, '100,00'],
    [0.0123, '0,0123'],
    [0.000014, '0,000014'],
    [0, '0,00'],
  ])('zeigt den Kurs %s so genau, dass er sich von null und vom Nachbarn unterscheidet', (price, text) => {
    expect(mountChart().getComponent(UxLineChart).props().formatAxisValue?.(price)).toBe(text)
  })

  it('meldet den gewählten Zeitraum und kennzeichnet den aktiven', async () => {
    const wrapper = mountChart()
    const ranges = wrapper.get('[role="group"][aria-label="Zeitraum"]').findAll('button')

    expect(ranges.map((button) => button.text())).toEqual(['1W', '1M', '3M', '1J', 'Max'])
    expect(ranges.filter((button) => button.attributes('aria-pressed') === 'true').map((button) => button.text())).toEqual(['1M'])
    await ranges[4].trigger('click')
    expect(wrapper.emitted('range-change')).toEqual([['max']])
  })

  it('nennt einen einzelnen Kurs als Text — eine Linie braucht zwei', () => {
    const wrapper = mountChart({ daily: [close('2026-08-27', 277.4)] })

    expect(wrapper.text()).toContain('Im gewählten Zeitraum gibt es erst einen Kurs: 277,40 EUR (27.08.2026).')
    expect(wrapper.findComponent(UxLineChart).exists()).toBe(false)
  })

  it('sagt ohne Punkte, ob noch geladen wird', async () => {
    const wrapper = mountChart({ daily: [], loading: true })

    expect(wrapper.text()).toContain('Lade…')
    await wrapper.setProps({ loading: false })
    expect(wrapper.text()).toContain('Keine Historie im gewählten Zeitraum.')
  })

  it('nennt an der Stelle des Diagramms, warum es fehlt', () => {
    const wrapper = mountChart({ daily: [], error: 'Tageshistorie konnte nicht geladen werden' })

    expect(wrapper.text()).toContain('Tageshistorie konnte nicht geladen werden')
    expect(wrapper.text()).not.toContain('Keine Historie')
  })

  it('nennt die Veränderung im Zeitraum erst, wenn dessen Kurse da sind', () => {
    expect(mountChart({ loading: true }).find('.period-change').exists()).toBe(false)
  })
})
