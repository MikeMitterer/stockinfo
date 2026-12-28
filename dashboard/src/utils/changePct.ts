import { changePercent } from '@mmit/ux-foundation/charts'

import type { DailyPoint, InstrumentSummary } from '../types'

/**
 * Veränderung über die gesamte Serie (erster → letzter Punkt).
 *
 * @returns Prozentwert, oder ``null`` bei weniger als zwei Punkten.
 */
export function periodChangePct(series: { y: number }[]): number | null {
  if (series.length < 2) return null
  return changePercent(series[0].y, series[series.length - 1].y)
}

/**
 * Der letzte Schlusskurs **vor** dem Tag des aktuellen Kurses.
 *
 * Nach Börsenschluss enthält die Reihe schon den Kurstag selbst; gegen ihn
 * gemessen wäre die Veränderung immer fast null.
 *
 * @param daily - Tagesschlusskurse, aufsteigend.
 * @param instrument - Das Papier mit seinem aktuellen Kurs.
 * @returns ``null`` ohne Kurszeitpunkt, ohne früheren Schlusskurs oder wenn
 *   dieser in einer anderen Währung steht.
 */
export function previousClose(
  daily: DailyPoint[],
  instrument: Pick<InstrumentSummary, 'latest_quote_time' | 'latest_currency'>,
): DailyPoint | null {
  if (!instrument.latest_quote_time) return null
  const quoteDay = new Date(instrument.latest_quote_time).toISOString().slice(0, 10)
  const found = daily.filter((point) => point.date < quoteDay).pop()
  return found && found.currency === instrument.latest_currency ? found : null
}
