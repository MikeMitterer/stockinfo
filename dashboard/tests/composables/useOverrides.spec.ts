import { afterEach, describe, expect, it, vi } from 'vitest'

// consola stummschalten — Fehlerpfad-Tests würden sonst rote Zeilen ausgeben.
import { sourceProvides, useOverrides } from '../../src/composables/useOverrides'
import { i18n } from '../../src/i18n'
import { makeInstrument } from '../fixtures/instrument'

afterEach(() => vi.unstubAllGlobals())

/*
 * Nacharbeit Sichtprüfung, I4: Die Vorrang-Regel steht an einer Stelle,
 * `sourceProvides()`; dieser Test deckt die Regel selbst ab, unabhängig von
 * den Komponenten, die sie aufrufen.
 */
describe('sourceProvides', () => {
  it('ist wahr, wenn die Quelle einen Wert liefert', () => {
    expect(sourceProvides(makeInstrument({ ter: 0.2 }), 'ter')).toBe(true)
  })

  it('ist falsch, wenn kein Wert gesetzt ist', () => {
    expect(sourceProvides(makeInstrument({ ter: null }), 'ter')).toBe(false)
  })

  it('ist falsch, wenn der Wert von Hand kommt (Zustand `manual`)', () => {
    // Die Quelle hat nichts geliefert — der wirksame Wert ist der eingetragene.
    const item = makeInstrument({ ter: 0.2, manual_ter: 0.2, manual_fields: ['ter'] })

    expect(sourceProvides(item, 'ter')).toBe(false)
  })

  it('ist wahr, wenn die Quelle einen eingetragenen Wert verdeckt (Zustand `shadowed`)', () => {
    const item = makeInstrument({ ter: 0.3, manual_ter: 0.2, shadowed_fields: ['ter'] })

    expect(sourceProvides(item, 'ter')).toBe(true)
  })
})

// Weg und Rumpf der Anfrage prüft `OpenDetails.spec.ts`.
describe('useOverrides.save', () => {
  it('nennt bei einer Ablehnung den übersetzten Grund des Backends, nicht nur „fehlgeschlagen“', async () => {
    // Vor T-141 blieb nur die Kategorie stehen; der Grund ging verloren.
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(
      JSON.stringify({ code: 'quote_unavailable', params: { identifier: 'EUNL.DE' } }),
      { status: 422 },
    )))
    const overrides = useOverrides()

    await overrides.save(makeInstrument(), { details: { ter: { value: 0.19, currency: null } } })

    expect(overrides.error.value).toContain(i18n.global.t('errors.overrides'))
    expect(overrides.error.value).toContain(
      i18n.global.t('errors.reason.quote_unavailable', { identifier: 'EUNL.DE' }),
    )
  })
})
