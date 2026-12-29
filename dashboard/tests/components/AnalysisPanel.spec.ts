import { mount } from '@vue/test-utils'
import { NSelect } from 'naive-ui'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

/** Die Stufen, die der Lauf gemeldet hat — je Fall gesetzt. */
const measured = vi.hoisted(() => ({
  stages: [] as Record<string, unknown>[],
}))

const DEFAULT_STAGES = [
  { role: 'quotes', source: 'yaml-file', seconds: 0.5, status: 'ok', detail: null },
  { role: 'daily', source: 'yaml-file', seconds: 0, status: 'skipped', detail: null },
]

vi.mock('../../src/composables/useAnalysis', () => ({
  useAnalysis: () => ({
    result: ref({
      symbol: 'EUNL.DE',
      isin: 'IE00B4L5Y983',
      total: 1.2,
      stages: measured.stages,
    }),
    loading: ref(false),
    error: ref(null),
    analyze: vi.fn(),
  }),
}))

/** Was `GET /sources` meldet — je Fall gesetzt. */
const configured = vi.hoisted(() => ({ sources: [] as Record<string, unknown>[] }))

vi.mock('../../src/composables/useSources', () => ({
  useSources: () => ({ sources: ref({ sources: configured.sources }), load: vi.fn() }),
}))

import AnalysisPanel from '../../src/components/AnalysisPanel.vue'
import { i18n } from '../../src/i18n'

/** Der gerenderte Text — die Verdrahtung ist in jedem Fall dieselbe. */
const rendered = (): string =>
  mount(AnalysisPanel, { global: { plugins: [i18n] }, props: { instruments: [] } }).text()

describe('AnalysisPanel', () => {
  beforeEach(() => {
    measured.stages = [...DEFAULT_STAGES]
    configured.sources = []
    i18n.global.locale.value = 'en'
  })

  it('rendert die Stages eines Ergebnisses', () => {
    const wrapper = mount(AnalysisPanel, {
      global: { plugins: [i18n] },
      props: { instruments: [] },
    })
    expect(wrapper.text()).toContain('yaml-file')
    expect(wrapper.text()).toContain('0.50')
    expect(wrapper.text()).toContain('1.20')
  })

  it.each([
    ['de', '0,50 s', '1,20 s'],
    ['en', '0.50 s', '1.20 s'],
  ] as const)('schreibt die Dauer in der Sprache der Oberfläche (%s)', (locale, stage, total) => {
    // Vor T-138 `toFixed(2)` + „s“: ein Dezimalpunkt auch in der deutschen Oberfläche.
    i18n.global.locale.value = locale
    const text = rendered()

    expect(text).toContain(stage)
    expect(text).toContain(total)
  })

  /*
   * Die Rolle wird übersetzt, der Quellenname nicht. Er soll in `sources.yaml`
   * wiederzufinden sein — ein übersetztes „Datei" führte beim Suchen ins Leere.
   */
  it('übersetzt Rolle und Status, lässt den Quellennamen roh', () => {
    const text = mount(AnalysisPanel, {
      global: { plugins: [i18n] },
      props: { instruments: [] },
    }).text()

    expect(text).toContain('Quote')
    expect(text).toContain('Daily series')
    expect(text).toContain('not asked')
    expect(text).not.toContain('analysis.role.')
  })

  /*
   * **Der Platzhalter hängt am `null`, nicht am Leerstring.** Naive zeigt ihn
   * nur, solange kein Wert gesetzt ist; ein `''` *ist* einer und ließe das
   * Feld leer und beschriftungslos erscheinen.
   *
   * Geprüft wird der Wert, den die Komponente an das Auswahlfeld reicht: Den
   * Platzhalter malt Naive erst im echten Popover-Layout, das `jsdom` nicht
   * aufbaut — am gerenderten Text wäre nichts zu sehen.
   */
  it('reicht dem Auswahlfeld kein leeres Symbol als Auswahl', () => {
    const wrapper = mount(AnalysisPanel, {
      global: { plugins: [i18n] },
      props: { instruments: [] },
    })

    expect(wrapper.findComponent(NSelect).props('value')).toBeNull()
  })

  // **Singular und Plural**, beide Sprachen: Ohne den Singular fiele `1 Zeilen`
  // niemandem auf.
  it.each([
    ['de', 1, '1 Zeile'],
    ['de', 3, '3 Zeilen'],
    ['en', 1, '1 row'],
    ['en', 3, '3 rows'],
  ])('setzt die Zeilenzahl in %s für %i zusammen', (locale, rows, expected) => {
    i18n.global.locale.value = locale as 'de' | 'en'
    measured.stages = [{ ...DEFAULT_STAGES[0], rows }]

    expect(rendered()).toContain(expected)
  })

  it.each([
    ['de', 'future', 'Gattung Terminkontrakt wird nicht geführt'],
    ['en', 'future', 'instrument type Future is not supported'],
    ['de', 'crypto', 'Gattung Krypto wird nicht geführt'],
  ])('nennt die nicht geführte Gattung in %s: %s', (locale, type, expected) => {
    i18n.global.locale.value = locale as 'de' | 'en'
    measured.stages = [{ ...DEFAULT_STAGES[0], status: 'empty', instrument_type: type }]

    expect(rendered()).toContain(expected)
  })

  // Die Gegenprobe: Was **weiter oben in der Kette** entstand, bleibt
  // wortgleich — diese Grenze ist bewusst nicht verschoben.
  it('reicht die Meldung aus der Kette unverändert durch', () => {
    measured.stages = [
      { ...DEFAULT_STAGES[0], status: 'empty', detail: 'openfigi führt EUNL.DE nicht' },
    ]

    expect(rendered()).toContain('openfigi führt EUNL.DE nicht')
  })

  it.each([
    ['de', 'konnte die Quelle nicht antworten. Das Serverprotokoll nennt den Grund.'],
    ['en', 'the source could not answer. The server log names the reason.'],
  ] as const)('verweist nur bei einem Fehler auf das Protokoll (%s)', (locale, expected) => {
    i18n.global.locale.value = locale
    expect(rendered()).not.toContain(expected)
    measured.stages = [{ ...DEFAULT_STAGES[0], status: 'error' }]

    expect(rendered()).toContain(expected)
  })

  it('nennt Quellen, die nicht arbeiten, einmal je Grund mit ihren Rollen', () => {
    const failed = { code: 'source_construction_failed', params: {} }
    const missing = { code: 'source_not_ready', params: { message: 'api_key fehlt' } }
    configured.sources = [
      { name: 'yaml-file', role: 'quotes', configured: true, reason: null },
      { name: 'broken', role: 'quotes', configured: false, reason: failed },
      { name: 'broken', role: 'daily', configured: false, reason: failed },
      { name: 'keyless', role: 'fx', configured: false, reason: missing },
    ]

    const entries = mount(AnalysisPanel, { global: { plugins: [i18n] }, props: { instruments: [] } })
      .findAll('.unusable li').map((entry) => entry.text())

    expect(entries).toEqual([
      'broken (Quote, Daily series): The source could not be started. The server log names the reason.',
      'keyless (FX): The source reports: api_key fehlt',
    ])
  })
})
