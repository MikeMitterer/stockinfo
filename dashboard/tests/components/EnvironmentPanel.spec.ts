import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it } from 'vitest'

import EnvironmentPanel from '../../src/components/EnvironmentPanel.vue'
import { i18n } from '../../src/i18n'

const env = {
  version: '0.5.0',
  database_path: 'data/stockinfo.db',
  cache_ttl_hours: 6,
  refresh_interval_minutes: 15,
  metadata_ttl_days: 7,
  default_exchange: 'XETR',
  strict_exchange: false,
  host: '0.0.0.0',
  port: 8000,
  openfigi_key_set: false,
  extraetf_etf_url: 'https://extraetf.com/de/etf-profile/{isin}',
  extraetf_stock_url: 'https://extraetf.com/de/stock-profile/{isin}',
  yahoo_url: 'https://de.finance.yahoo.com/quote/{symbol}/',
}

beforeEach(() => {
  i18n.global.locale.value = 'de'
})

describe('EnvironmentPanel', () => {
  it('nennt den Grund, wenn die Umgebung nicht geladen werden konnte', () => {
    const wrapper = mount(EnvironmentPanel, {
      props: { env: null, error: 'Environment konnte nicht geladen werden' }, global: { plugins: [i18n] },
    })

    expect(wrapper.text()).toContain('Environment konnte nicht geladen werden')
  })

  it('verlinkt .env.example ins GH-Repo (neuer Tab, noopener)', () => {
    const wrapper = mount(EnvironmentPanel, { props: { env }, global: { plugins: [i18n] } })
    const link = wrapper.find('.source-note a')
    expect(link.exists()).toBe(true)
    expect(link.text()).toBe('.env.example')
    expect(link.attributes('href')).toContain('/MikeMitterer/stockinfo/blob/master/.env.example')
    expect(link.attributes('target')).toBe('_blank')
    expect(link.attributes('rel')).toContain('noopener')
  })

  it('erklärt die Strikte Börse (Fehler statt Fallback) am Begriff', () => {
    /*
     * Die Erklärung stand früher als Dauertext unter dem Wert; seit T-13 hängt
     * sie am Fragezeichen daneben. Sichtbar wird sie erst beim Überfahren —
     * lesbar ist sie aber immer, als zugänglicher Name des Auslösers.
     */
    const wrapper = mount(EnvironmentPanel, { props: { env }, global: { plugins: [i18n] } })
    const hint = wrapper.find('.env__term .ux-hint__trigger')

    expect(hint.exists()).toBe(true)
    expect(hint.attributes('aria-label')).toContain('404')
  })

  it('nennt das wirksame Refresh-Intervall in Minuten', () => {
    // Seit T-136 auch kürzer als eine Stunde; die API liefert das wirksame Intervall.
    const wrapper = mount(EnvironmentPanel, { props: { env }, global: { plugins: [i18n] } })

    expect(wrapper.find('.hint').text()).toContain('alle 15 Minuten')
  })

  it('führt vom Begriff auf die Börsentabelle', () => {
    // Erklärung und Vertiefung gehören zusammen — sonst sucht man selbst.
    const wrapper = mount(EnvironmentPanel, { props: { env }, global: { plugins: [i18n] } })

    expect(wrapper.find('.env__term .ux-hint__trigger').attributes('href')).toBe('#/exchanges')
  })
})
