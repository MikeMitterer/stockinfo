/** Ein reines Kalenderdatum wie `2026-10-01`, ohne Uhrzeit und Zeitzone. */
const dateOnlyPattern = /^(\d{4})-(\d{2})-(\d{2})$/

/**
 * Formatiert einen ISO-Zeitstempel lokalisiert (Datum + Uhrzeit).
 *
 * Ein reines Datum (`2026-10-01`, etwa der Tag eines Schlusskurses) erscheint
 * nur als Datum. `new Date('2026-10-01')` läse es als Mitternacht UTC und
 * zeigte je nach Zeitzone eine erfundene Uhrzeit oder sogar den Vortag.
 *
 * @param iso - ISO-8601-Zeitstempel (z.B. aus `quote_time`) oder reines Datum.
 * @param locale - aktive Locale (z.B. 'de' | 'en').
 * @returns Lokalisiertes „13. Aug. 2026, 09:41" bzw. „01.10.2026"; bei
 *   ungültigem Input der Rohwert.
 */
export function formatDateTime(iso: string, locale: string): string {
  const dateOnly = dateOnlyPattern.exec(iso)
  if (dateOnly) {
    const [, year, month, day] = dateOnly
    const date = new Date(Number(year), Number(month) - 1, Number(day))
    return new Intl.DateTimeFormat(locale, { dateStyle: 'medium' }).format(date)
  }
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat(locale, { dateStyle: 'medium', timeStyle: 'short' }).format(date)
}

/**
 * Welche Teile eines Tages im Kursverlauf stehen: `day` „27.08.“,
 * `month` „08/2026“, `full` „27.08.2026“.
 */
const chartDayStyles = {
  day: { day: '2-digit', month: '2-digit' },
  month: { month: '2-digit', year: 'numeric' },
  full: { day: '2-digit', month: '2-digit', year: 'numeric' },
} satisfies Record<string, Intl.DateTimeFormatOptions>

/**
 * Formatiert einen Tag des Kursverlaufs.
 *
 * Tageskurse sind reine Kalendertage und stehen auf Mitternacht UTC; sie
 * werden auch in UTC gelesen, sonst zeigten Zeitzonen westlich davon den
 * Vortag.
 *
 * @param time - Mitternacht UTC des Tages in Millisekunden.
 * @param locale - Sprache der Oberfläche, etwa `de` oder `en`.
 * @param style - Welche Teile des Datums erscheinen.
 */
export function formatChartDay(time: number, locale: string, style: keyof typeof chartDayStyles): string {
  return new Intl.DateTimeFormat(locale, { ...chartDayStyles[style], timeZone: 'UTC' }).format(time)
}
