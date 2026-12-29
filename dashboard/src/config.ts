/** Basis-URL der StockInfo-API.
 *
 * Leer (Default) → relative Aufrufe (`/quote/…`): in Prod same-origin (FastAPI
 * serviert das Dashboard), im Dev leitet der vite-Proxy die API-Präfixe ans
 * Backend weiter. Über `VITE_API_BASE_URL` bei Bedarf überschreibbar.
 */
export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? ''

/** Vollständige Adresse eines API-Pfads zum Anzeigen und Kopieren; ohne Basis gilt der Ursprung der Seite. */
export function absoluteApiUrl(path: string): string {
  return new URL(`${API_BASE_URL}${path}`, window.location.origin).toString()
}

/** Projekt und Anleitung für zusätzliche Plugin-Handelsplätze. */
export const REPOSITORY_URL = 'https://github.com/MikeMitterer/stockinfo'
export const PLUGIN_AUTHORS_URL = `${REPOSITORY_URL}/blob/master/docs/plugin-authors.md`
export const LICENSE_URLS = {
  de: `${REPOSITORY_URL}/blob/master/LICENSE.de.txt`,
  en: `${REPOSITORY_URL}/blob/master/LICENSE`,
} as const
export const LICENSING_URL = `${REPOSITORY_URL}/blob/master/LICENSING.md`
export const FINANCIAL_CONTENT_URL = 'https://www.mangolila.at/impressum/haftungsausschluss-disclaimer-finanzinhalte/'
export const MANGOLILA_URL = 'https://www.mangolila.at/'

/** Beispiel dafür, wo MSCI die Nummer eines Index zeigt: in der Adresse seiner Seite. */
export const MSCI_INDEX_EXAMPLE = {
  name: 'MSCI Emerging Markets',
  code: '891800',
  url: 'https://www.msci.com/indexes/index/891800/msci-em-emerging-markets-index',
} as const
