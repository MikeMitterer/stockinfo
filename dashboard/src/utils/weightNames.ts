import { i18n } from '../i18n'

/** Englische Ländernamen der Quellen, die der Browser anders schreibt. */
const REGION_ALIASES: Record<string, string> = { Turkey: 'TR', 'Czech Republic': 'CZ' }

const LETTERS = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ']

let regionCodes: Map<string, string> | undefined

/**
 * Englischer Ländername → ISO-Code, aus den Sprachdaten des Browsers.
 *
 * Die Quellen nennen Länder englisch und ohne Code. Der Browser kennt alle
 * Namen je Sprache; eine eigene Länderliste entfällt damit.
 */
function codesByEnglishName(): Map<string, string> {
  if (regionCodes) return regionCodes
  regionCodes = new Map()
  for (const style of ['long', 'short'] as const) {
    const names = new Intl.DisplayNames('en', { type: 'region', style, fallback: 'none' })
    for (const first of LETTERS) {
      for (const second of LETTERS) {
        const name = names.of(first + second)
        if (name) regionCodes.set(name, first + second)
      }
    }
  }
  for (const [name, code] of Object.entries(REGION_ALIASES)) regionCodes.set(name, code)
  return regionCodes
}

function countryLabel(name: string, locale: string): string {
  // Die Quellen schreiben englisch; der Browser kürzte dort zu „US“ und „UK“.
  if (locale === 'en') return name
  const code = codesByEnglishName().get(name)
  if (!code) return name
  return new Intl.DisplayNames(locale, { type: 'region', style: 'short' }).of(code) ?? name
}

function sectorLabel(name: string): string {
  const key = `sectors.${name.toLowerCase().replace(/[^a-z]+/g, '_')}`
  return i18n.global.te(key) ? i18n.global.t(key) : name
}

/**
 * Der Name eines Anteils in der Sprache der Oberfläche.
 *
 * Länder und Sektoren haben eine Übersetzung. Alles andere erscheint so, wie
 * die Quelle oder die eigene Eingabe es schreibt.
 *
 * @param field - Name des Detailfelds, etwa `countries`.
 * @param name - Name des Anteils, wie das Backend ihn liefert.
 * @param locale - Sprache der Oberfläche.
 */
export function weightLabel(field: string, name: string, locale: string): string {
  if (field === 'countries') return countryLabel(name, locale)
  return field === 'sectors' ? sectorLabel(name) : name
}
