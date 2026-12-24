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

/**
 * Formatiert einen Kurs; unter eins mit bis zu vier Nachkommastellen, damit
 * ein sehr kleiner Kurs (etwa eine Kryptowährung) nicht als 0,00 erscheint.
 *
 * @param value - Der Kurs.
 * @param locale - Sprache der Oberfläche, etwa `de` oder `en`.
 */
export function formatPrice(value: number, locale: string): string {
  return value.toLocaleString(locale, {
    ...TWO_DECIMALS,
    maximumFractionDigits: Math.abs(value) < 1 ? 4 : 2,
  })
}
