/** Zwei feste Nachkommastellen — für Kurse, Geldbeträge und Kennzahlen. */
export const TWO_DECIMALS: Intl.NumberFormatOptions = {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
}

/**
 * Formatiert eine Zahl mit zwei Nachkommastellen in der Sprache der Oberfläche.
 *
 * @param value - Die Zahl.
 * @param locale - Sprache der Oberfläche, etwa `de` oder `en`.
 * @returns Die Zahl mit Tausender- und Dezimaltrennzeichen dieser Sprache.
 */
export function formatTwoDecimals(value: number, locale: string): string {
  return value.toLocaleString(locale, TWO_DECIMALS)
}

/** Mehr Stellen hat kein Kurs; darunter liegen nur Rechenreste der Achse. */
const MAX_PRICE_DECIMALS = 12

/**
 * Formatiert einen Kurs mit zwei Nachkommastellen und mehr, wenn er sie hat:
 * bis zu drei, unter eins so viele, dass vier gültige Ziffern stehen bleiben.
 * So bleiben 1,151 und 1,154 unterscheidbar, und 0,000014 wird nicht zu 0,00.
 *
 * @param value - Der Kurs.
 * @param locale - Sprache der Oberfläche, etwa `de` oder `en`.
 */
export function formatPrice(value: number, locale: string): string {
  const magnitude = value === 0 ? 0 : Math.floor(Math.log10(Math.abs(value)))
  return value.toLocaleString(locale, {
    ...TWO_DECIMALS,
    maximumFractionDigits: Math.min(Math.max(3, 3 - magnitude), MAX_PRICE_DECIMALS),
  })
}
