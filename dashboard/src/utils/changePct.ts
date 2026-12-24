import { changePercent } from '@mmit/ux-foundation/charts'

/**
 * Veränderung über die gesamte Serie (erster → letzter Punkt).
 *
 * @returns Prozentwert, oder ``null`` bei weniger als zwei Punkten.
 */
export function periodChangePct(series: { y: number }[]): number | null {
  if (series.length < 2) return null
  return changePercent(series[0].y, series[series.length - 1].y)
}
