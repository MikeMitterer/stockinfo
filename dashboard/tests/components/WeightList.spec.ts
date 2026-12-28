import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it } from 'vitest'

import WeightList from '../../src/components/WeightList.vue'
import { i18n } from '../../src/i18n'
import type { DetailValue, WeightShare } from '../../src/types'

const previousLocale = i18n.global.locale.value
afterEach(() => { i18n.global.locale.value = previousLocale })

function mountWeights(field: string, shares: WeightShare[] | null, overrides: Partial<DetailValue<WeightShare[]>> = {}) {
  return mount(WeightList, {
    props: {
      field,
      label: 'Gewichtung',
      value: {
        value: shares, unit: 'percent', currency: null, origin: 'provider', source: 'sample', as_of: '2026-10-30',
        shadowed: false, manual_value: null, manual_currency: null, ...overrides,
      },
    },
    global: { plugins: [i18n] },
  })
}

const rowTexts = (wrapper: ReturnType<typeof mountWeights>) =>
  wrapper.findAll('li').map((row) => row.findAll('span:not([aria-hidden] *)').slice(0, 2).map((cell) => cell.text()))

describe('Gewichtung im Detailbereich', () => {
  it.each([
    ['de', [['USA', '70,50 %'], ['Tschechien', '4,50 %'], ['Übrige', '25,00 %']], 'Stand: 30.10.2026'],
    ['en', [['United States', '70.50 %'], ['Czech Republic', '4.50 %'], ['Other', '25.00 %']], 'As of Oct 30, 2026'],
  ] as const)('nennt Länder, Rest und Stand in der Sprache der Oberfläche (%s)', (locale, expected, asOf) => {
    i18n.global.locale.value = locale
    const wrapper = mountWeights('countries', [
      { name: 'United States', percentage: 70.5 },
      { name: 'Czech Republic', percentage: 4.5 },
    ])
    expect(rowTexts(wrapper)).toEqual(expected)
    expect(wrapper.text()).toContain(asOf)
  })

  it('übersetzt bekannte Sektoren und lässt unbekannte stehen', () => {
    i18n.global.locale.value = 'de'
    const wrapper = mountWeights('sectors', [
      { name: 'Consumer Non-Cyclicals', percentage: 60 },
      { name: 'Space Mining', percentage: 40 },
    ])
    // Zusammen 100 Prozent: keine Zeile „Übrige“.
    expect(rowTexts(wrapper).map(([name]) => name)).toEqual(['Nichtzyklischer Konsum', 'Space Mining'])
  })

  it('zeigt einen Rundungsrest nicht als eigene Zeile', () => {
    expect(mountWeights('countries', [{ name: 'Japan', percentage: 99.97 }]).findAll('li')).toHaveLength(1)
  })

  it('erklärt, warum eine Gewichtung fehlt', () => {
    i18n.global.locale.value = 'de'
    const wrapper = mountWeights('countries', null, { origin: null, source: null, as_of: null })
    expect(wrapper.find('li').exists()).toBe(false)
    expect(wrapper.html()).toContain('keine Gewichtung gespeichert')
  })

  it('kennzeichnet einen eigenen Wert', () => {
    i18n.global.locale.value = 'de'
    const wrapper = mountWeights('countries', [{ name: 'Japan', percentage: 100 }], { origin: 'manual', source: null })
    expect(wrapper.text()).toContain('Eigener Wert vom 30.10.2026')
  })
})
