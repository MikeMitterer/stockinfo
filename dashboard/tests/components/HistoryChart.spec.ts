import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { UxLineChart } from '@mmit/ux-foundation/charts'

import HistoryChart from '../../src/components/HistoryChart.vue'
import { i18n } from '../../src/i18n'
import type { RangeKey } from '../../src/types'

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

function mountChart(props: Record<string, unknown> = {}) {
  return mount(HistoryChart, {
    props: {
      series: [{ x: Date.parse('2026-08-25'), y: 100 }, { x: DAY, y: 102.34 }],
      currency: 'EUR',
      symbol: 'EUNL.DE',
      range: '1m' as RangeKey,
      loading: false,
      ...props,
    },
    global: { plugins: [i18n] },
  })
}

beforeEach(() => {
  i18n.global.locale.value = 'de'
})

describe('HistoryChart', () => {
  it.each([
    ['de', '+2,34 %', '27.08.', '27.08.2026', '1.234,50', 'Kurshistorie EUNL.DE, 1M: +2,34 %'],
    ['en', '+2.34 %', '08/27', '08/27/2026', '1,234.50', 'Price history EUNL.DE, 1M: +2.34 %'],
  ] as const)('beschriftet Kurs, Datum und Veränderung in %s', (locale, change, axis, tooltip, price, label) => {
    i18n.global.locale.value = locale
    const wrapper = mountChart()
    const chart = wrapper.getComponent(UxLineChart).props()

    expect(wrapper.get('.change').text()).toBe(`▲ ${change}`)
    expect(chart.formatPercent?.(2.34)).toBe(change)
    expect(chart.formatDate(DAY, 'axis')).toBe(axis)
    expect(chart.formatDate(DAY, 'tooltip')).toBe(tooltip)
    expect(chart.formatValue(1234.5)).toBe(price)
    expect(chart.chartLabel).toBe(label)
    expect(chart.percentAxis).toBe(true)
  })

  it('zeigt im Tagesverlauf Uhrzeiten', () => {
    const chart = mountChart({ range: 'intraday' }).getComponent(UxLineChart).props()
    const time = new Date(2026, 7, 27, 14, 5).getTime()

    expect(chart.formatDate(time, 'axis')).toBe('14:05')
    expect(chart.formatDate(time, 'tooltip')).toBe('27.08., 14:05')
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
    expect(mountChart().getComponent(UxLineChart).props().formatValue(price)).toBe(text)
  })

  it('meldet den gewählten Zeitraum und kennzeichnet den aktiven', async () => {
    const wrapper = mountChart()
    const ranges = wrapper.get('[role="group"][aria-label="Zeitraum"]').findAll('button')

    expect(ranges.map((button) => button.text())).toEqual(['1T', '1W', '1M', '3M', '1J', 'Max'])
    expect(ranges.filter((button) => button.attributes('aria-pressed') === 'true').map((button) => button.text())).toEqual(['1M'])
    await ranges[5].trigger('click')
    expect(wrapper.emitted('range-change')).toEqual([['max']])
  })

  it('nennt einen einzelnen Kurs als Text — eine Linie braucht zwei', () => {
    const wrapper = mountChart({ series: [{ x: DAY, y: 277.4 }] })

    expect(wrapper.text()).toContain('Im gewählten Zeitraum gibt es erst einen Kurs: 277,40 EUR (27.08.2026).')
    expect(wrapper.getComponent(UxLineChart).props('lines')[0].points).toEqual([])
  })

  it('sagt ohne Punkte, ob noch geladen wird', async () => {
    const wrapper = mountChart({ series: [], loading: true })

    expect(wrapper.text()).toContain('Lade…')
    await wrapper.setProps({ loading: false })
    expect(wrapper.text()).toContain('Keine Historie im gewählten Zeitraum.')
  })
})
