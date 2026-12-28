/**
 * Die Indizes der Hilfeseite: was es gibt und wie weit die Kurse reichen.
 *
 * Gemessen am `CHECKED_ON` durch Aufnahme jedes Kürzels in eine Instanz mit
 * den mitgelieferten Online-Quellen. Das Angebot gehört den Anbietern und kann
 * sich ändern; die Seite nennt deshalb das Datum der Prüfung.
 */

/** Tag der Messung. */
export const CHECKED_ON = '2026-12-28'

export const INDEX_CURRENCIES = ['USD', 'EUR', 'GBP', 'CHF', 'JPY'] as const
export type IndexCurrency = (typeof INDEX_CURRENCIES)[number]

/** MSCIs Berechnungsarten: Kurs, Netto- und Brutto-Gesamtertrag. */
export const INDEX_VARIANTS = ['STRD', 'NETR', 'GRTR'] as const
export type IndexVariant = (typeof INDEX_VARIANTS)[number]

type Combination = `${IndexCurrency}-${IndexVariant}`

export interface MsciIndex {
  /** MSCIs Indexnummer. */
  code: string
  name: string
  /** Kombinationen mit langer Kursreihe und ihr erster Tag. */
  series: Partial<Record<Combination, string>>
  /** Kombinationen, die nur den aktuellen Kurs liefern. */
  quoteOnly: Partial<Record<IndexCurrency, readonly IndexVariant[]>>
}

const ALL = INDEX_VARIANTS
const WITH_DIVIDENDS: readonly IndexVariant[] = ['NETR', 'GRTR']

/** Auswahlwert für eine Nummer, die nicht in der Liste steht. */
export const CUSTOM_INDEX = 'custom'

const MSCI_WORLD: MsciIndex = {
  code: '990100',
  name: 'MSCI World',
  series: { 'USD-STRD': '1972-01-03' },
  quoteOnly: { USD: WITH_DIVIDENDS, EUR: ['GRTR'], GBP: ALL, CHF: ALL, JPY: ALL },
}
const MSCI_ACWI: MsciIndex = {
  code: '892400',
  name: 'MSCI ACWI',
  series: { 'USD-STRD': '1988-01-01' },
  quoteOnly: { USD: WITH_DIVIDENDS, EUR: WITH_DIVIDENDS, GBP: ALL, CHF: ALL, JPY: ALL },
}

export const MSCI_INDEXES: readonly MsciIndex[] = [
  MSCI_WORLD,
  MSCI_ACWI,
  { code: '891800', name: 'MSCI Emerging Markets', series: {}, quoteOnly: { USD: ALL, EUR: WITH_DIVIDENDS, GBP: ALL, CHF: ALL } },
  { code: '106230', name: 'MSCI World Small Cap', series: { 'USD-STRD': '2008-07-30' }, quoteOnly: { USD: WITH_DIVIDENDS, EUR: ALL, GBP: ALL } },
  { code: '664185', name: 'MSCI World IMI', series: { 'USD-STRD': '2007-06-05' }, quoteOnly: { USD: WITH_DIVIDENDS } },
  { code: '664204', name: 'MSCI ACWI IMI', series: {}, quoteOnly: { USD: ALL } },
  {
    code: '990500',
    name: 'MSCI Europe',
    series: { 'EUR-STRD': '1998-12-31', 'EUR-NETR': '1998-12-31' },
    quoteOnly: { USD: ['NETR'], EUR: ['GRTR'], GBP: ['STRD', 'GRTR'], CHF: ALL },
  },
  // Derselbe Markt unter einer zweiten Nummer; nur sie hat die Reihe in USD.
  { code: '125904', name: 'MSCI Europe (USD)', series: { 'USD-STRD': '1990-01-02' }, quoteOnly: { USD: WITH_DIVIDENDS } },
  { code: '106400', name: 'MSCI EMU', series: {}, quoteOnly: { USD: ALL, EUR: ALL, GBP: ALL, CHF: ALL } },
  { code: '984000', name: 'MSCI USA', series: {}, quoteOnly: { USD: ALL, EUR: ['STRD'], GBP: ALL, CHF: ALL } },
  { code: '990200', name: 'MSCI North America', series: {}, quoteOnly: { USD: ALL, EUR: ALL, GBP: ALL, CHF: ALL } },
  { code: '990300', name: 'MSCI EAFE', series: {}, quoteOnly: { USD: ALL, EUR: WITH_DIVIDENDS } },
  { code: '990800', name: 'MSCI Pacific', series: {}, quoteOnly: { USD: ALL } },
  { code: '939200', name: 'MSCI Japan', series: {}, quoteOnly: { USD: ['STRD', 'NETR'], EUR: ['GRTR'], GBP: ALL, CHF: ALL, JPY: ALL } },
  { code: '302400', name: 'MSCI China', series: {}, quoteOnly: { USD: ALL, EUR: ALL } },
  { code: '935600', name: 'MSCI India', series: {}, quoteOnly: { USD: ALL, EUR: ALL } },
]

/** Was eine Auswahl an Kursen erwarten lässt. */
export type Availability =
  | { kind: 'series'; since: string }
  | { kind: 'quote' | 'none' | 'unknown' }

/** Setzt das Kürzel eines MSCI-Index zusammen, etwa `^990100-USD-STRD`. */
export function msciSymbol(code: string, currency: IndexCurrency, variant: IndexVariant): string {
  return `^${code}-${currency}-${variant}`
}

/**
 * Sagt, was die Messung zu einer Auswahl ergab.
 *
 * @param index - Der gemessene Index; `undefined` bei einer eigenen Nummer.
 */
export function availabilityOf(
  index: MsciIndex | undefined,
  currency: IndexCurrency,
  variant: IndexVariant,
): Availability {
  if (!index) return { kind: 'unknown' }
  const since = index.series[`${currency}-${variant}`]
  if (since) return { kind: 'series', since }
  return { kind: index.quoteOnly[currency]?.includes(variant) ? 'quote' : 'none' }
}

export interface SeriesOption {
  currency: IndexCurrency
  variant: IndexVariant
  since: string
}

/** Alle Kombinationen eines Index mit langer Kursreihe. */
export function seriesOptions(index: MsciIndex): SeriesOption[] {
  return INDEX_CURRENCIES.flatMap((currency) =>
    INDEX_VARIANTS.flatMap((variant) => {
      const since = index.series[`${currency}-${variant}`]
      return since ? [{ currency, variant, since }] : []
    }),
  )
}

/** Die beiden Kürzel, die der Hinweis am Eingabefeld nennt. */
export const WORLD_SYMBOL = msciSymbol(MSCI_WORLD.code, 'USD', 'STRD')
export const ACWI_SYMBOL = msciSymbol(MSCI_ACWI.code, 'USD', 'STRD')

/** Ein Index mit langer Kursreihe, fertig zum Kopieren. */
export interface ListedIndex {
  name: string
  symbol: string
  currency: string
  /** Erster Tag der Kursreihe. */
  since: string
  /** Der Index rechnet Dividenden ein. */
  withDividends?: boolean
}

/** Alle Indizes mit langer Kursreihe: die von MSCI, die übrigen nach Region. */
export const LISTED_INDEXES: Readonly<Record<'msci' | 'america' | 'europe' | 'asia', readonly ListedIndex[]>> = {
  msci: MSCI_INDEXES.flatMap((index) =>
    seriesOptions(index).map(({ currency, variant, since }) => ({
      name: index.name,
      symbol: msciSymbol(index.code, currency, variant),
      currency,
      since,
      withDividends: variant !== 'STRD',
    })),
  ),
  america: [
    { name: 'S&P 500', symbol: '^GSPC', currency: 'USD', since: '1928-01-23' },
    { name: 'S&P 500 Total Return', symbol: '^SP500TR', currency: 'USD', since: '1988-01-04', withDividends: true },
    { name: 'Nasdaq-100', symbol: '^NDX', currency: 'USD', since: '1985-10-01' },
    { name: 'Nasdaq Composite', symbol: '^IXIC', currency: 'USD', since: '1971-02-05' },
    { name: 'Dow Jones', symbol: '^DJI', currency: 'USD', since: '1992-01-02' },
    { name: 'Russell 2000', symbol: '^RUT', currency: 'USD', since: '1987-09-10' },
  ],
  europe: [
    { name: 'DAX', symbol: '^GDAXI', currency: 'EUR', since: '1987-12-30', withDividends: true },
    { name: 'MDAX', symbol: '^MDAXI', currency: 'EUR', since: '1996-02-29', withDividends: true },
    { name: 'SDAX', symbol: '^SDAXI', currency: 'EUR', since: '2013-03-05', withDividends: true },
    { name: 'TecDAX', symbol: '^TECDAX', currency: 'EUR', since: '1998-01-02', withDividends: true },
    { name: 'ATX', symbol: '^ATX', currency: 'EUR', since: '1992-11-11' },
    { name: 'SMI', symbol: '^SSMI', currency: 'CHF', since: '1990-11-09' },
    { name: 'Euro Stoxx 50', symbol: '^STOXX50E', currency: 'EUR', since: '2007-03-30' },
    { name: 'Stoxx Europe 600', symbol: '^STOXX', currency: 'EUR', since: '2004-04-26' },
    { name: 'FTSE 100', symbol: '^FTSE', currency: 'GBP', since: '1984-01-03' },
    { name: 'CAC 40', symbol: '^FCHI', currency: 'EUR', since: '1990-03-01' },
    { name: 'FTSE MIB', symbol: 'FTSEMIB.MI', currency: 'EUR', since: '1997-12-31' },
  ],
  asia: [
    { name: 'Nikkei 225', symbol: '^N225', currency: 'JPY', since: '1965-01-05' },
    { name: 'Hang Seng', symbol: '^HSI', currency: 'HKD', since: '1986-12-31' },
  ],
}
