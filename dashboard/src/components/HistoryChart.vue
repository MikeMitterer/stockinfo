<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  changePercent,
  UxLineChart,
  UxRangeSelector,
  type ChartLine,
  type DateContext,
  type RangeOption,
} from '@mmit/ux-foundation/charts'

import { periodChangePct, previousClose } from '../utils/changePct'
import { formatChartDay, formatDateTime } from '../utils/datetime'
import { formatPrice, TWO_DECIMALS } from '../utils/numberFormat'
import type { DailyPoint, InstrumentSummary, RangeKey } from '../types'

/**
 * Der Kursverlauf eines Papiers. Seinen Namen nennt die Zeile darüber.
 *
 * Der Kopf nennt den aktuellen Kurs, das Diagramm die Tagesschlusskurse.
 * Diagramm, Achsen und Farben liefert das Fundament (`UxLineChart`). Hier
 * steht, welche Zeiträume es gibt und wie Kurs, Datum und Veränderung in der
 * Sprache der Oberfläche aussehen.
 */
const props = defineProps<{
  instrument: InstrumentSummary
  /** Tagesschlusskurse des Zeitraums, aufsteigend. */
  daily: DailyPoint[]
  range: RangeKey
  loading: boolean
  /** Übersetzte Meldung, wenn die Kurse nicht zu laden waren. */
  error: string | null
}>()

const emit = defineEmits<{
  (event: 'range-change', range: RangeKey): void
}>()

const { t, locale } = useI18n()

/** Ab dieser Spanne braucht die Achse das Jahr: Tag und Monat kämen mehrfach vor. */
const YEAR_ON_AXIS_MS = 400 * 86_400_000

const ranges = computed<RangeOption<RangeKey>[]>(() => [
  { value: '1w', label: t('chart.ranges.oneWeek') },
  { value: '1m', label: t('chart.ranges.oneMonth') },
  { value: '3m', label: t('chart.ranges.threeMonths') },
  { value: '1y', label: t('chart.ranges.oneYear') },
  { value: 'max', label: t('chart.ranges.max') },
])

const series = computed(() => props.daily.map((point) => ({ x: Date.parse(point.date), y: point.close })))

/*
 * Eine Linie braucht zwei Punkte, und einzelne Punkte zeichnet das Diagramm
 * nicht. Ein einzelner Kurs steht deshalb als Text da statt in einem leeren
 * Diagramm.
 */
const lines = computed<ChartLine[]>(() => {
  const points = series.value
  if (points.length < 2) return []
  const [first] = points
  return [
    // Gerade von Schlusskurs zu Schlusskurs: Dazwischen hat niemand gemessen.
    { id: 'price', label: t('chart.priceLabel'), points, straight: true, markLast: true },
    {
      id: 'start',
      label: t('chart.startLabel'),
      emphasis: 'dashed',
      points: [first, { x: points[points.length - 1].x, y: first.y }],
    },
  ]
})

/** Eine Veränderung, wie sie im Kopf steht; der Pfeil, weil Farbe nie allein informiert. */
interface Change {
  arrow: string
  tone: 'up' | 'down' | 'flat'
  text: string
}

/** Formatiert eine Veränderung mit Vorzeichen, etwa „+2,34 %“. */
function percentText(value: number): string {
  return t('common.percent', {
    value: value.toLocaleString(locale.value, { ...TWO_DECIMALS, signDisplay: 'exceptZero' }),
  })
}

function describeChange(percent: number | null): Change | null {
  if (percent === null) return null
  const text = percentText(percent)
  if (percent === 0) return { arrow: '→', tone: 'flat', text }
  return percent > 0 ? { arrow: '▲', tone: 'up', text } : { arrow: '▼', tone: 'down', text }
}

/** Hängt die Währung an, sofern bekannt. */
function withCurrency(price: string): string {
  const currency = props.instrument.latest_currency
  return currency ? `${price} ${currency}` : price
}

const priceText = computed(() => {
  const price = props.instrument.latest_price
  return price === null ? null : withCurrency(formatPrice(price, locale.value))
})

const priceTime = computed(() => {
  const time = props.instrument.latest_quote_time
  return time ? formatDateTime(time, locale.value) : undefined
})

const lastClose = computed(() => previousClose(props.daily, props.instrument))

const dayChange = computed(() => {
  const reference = lastClose.value
  const price = props.instrument.latest_price
  return reference && price !== null ? describeChange(changePercent(reference.close, price)) : null
})

// Während des Ladens stehen noch die Kurse des vorigen Zeitraums da.
const periodChange = computed(() =>
  props.loading ? null : describeChange(periodChangePct(series.value)),
)

/*
 * Als `computed`, damit ein Sprachwechsel neue Funktionen ergibt: Daran
 * erkennt das Diagramm, dass es neu zeichnen muss.
 */
const formatters = computed(() => {
  const language = locale.value
  const start = series.value[0]
  const end = series.value[series.value.length - 1]
  const axisStyle = start && end.x - start.x > YEAR_ON_AXIS_MS ? 'month' : 'day'
  return {
    axisValue: (price: number) => formatPrice(price, language),
    value: (price: number) => {
      const text = withCurrency(formatPrice(price, language))
      const change = start && price !== start.y ? changePercent(start.y, price) : null
      return change === null ? text : `${text} (${percentText(change)} ${t('chart.vsStart')})`
    },
    date: (time: number, context: DateContext) =>
      formatChartDay(time, language, context === 'tooltip' ? 'full' : axisStyle),
  }
})

const emptyText = computed(() => {
  if (props.loading) return t('chart.loading')
  if (props.error) return props.error
  const [only] = series.value
  if (!only) return t('chart.empty')
  return t('chart.single', {
    price: withCurrency(formatPrice(only.y, locale.value)),
    time: formatChartDay(only.x, locale.value, 'full'),
  })
})

/** Was das Diagramm zeigt, in einem Satz — ein Canvas ist für Hilfstechnik stumm. */
const chartLabel = computed(() => {
  const named = {
    symbol: props.instrument.symbol,
    range: ranges.value.find((option) => option.value === props.range)?.label ?? '',
  }
  return periodChange.value === null
    ? t('chart.canvasLabel', named)
    : t('chart.canvasLabelChange', { ...named, change: periodChange.value.text })
})
</script>

<template>
  <div class="chart">
    <div class="head">
      <p v-if="priceText" class="now">
        <span class="price" :title="priceTime">{{ priceText }}</span>
        <span v-if="dayChange && lastClose" class="day-change" :class="dayChange.tone">
          {{ dayChange.arrow }} {{ dayChange.text }}
          <span class="note">{{ t('chart.since', { date: formatChartDay(Date.parse(lastClose.date), locale, 'day') }) }}</span>
        </span>
      </p>
      <div class="tools">
        <span v-if="periodChange" class="period-change" :class="periodChange.tone">
          <span class="note">{{ t('chart.periodChange') }}</span>
          {{ periodChange.arrow }} {{ periodChange.text }}
        </span>
        <UxRangeSelector
          :model-value="range"
          :options="ranges"
          :group-label="t('chart.rangeLabel')"
          @update:model-value="emit('range-change', $event)"
        />
      </div>
    </div>
    <!-- Ohne Linie bleibt es beim Satz; das Diagramm hielte seine volle Höhe leer frei. -->
    <p v-if="!loading && lines.length === 0" class="missing">{{ emptyText }}</p>
    <UxLineChart
      v-else
      :lines="lines"
      :format-value="formatters.value"
      :format-axis-value="formatters.axisValue"
      :format-date="formatters.date"
      :chart-label="chartLabel"
      :empty-text="emptyText"
    />
  </div>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem 1rem;
  margin-bottom: 0.75rem;
  // Bei Platzmangel fallen die Knöpfe in eine eigene volle Zeile. Ohne den
  // Umbruch ragte „Max“ bei 371 px über den Rand (gemessen).
  flex-wrap: wrap;
}

.now {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 0 0.75rem;
  margin: 0;
}

.price {
  font-size: var(--font-xl);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.tools { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; margin-left: auto; }

.missing { @include muted(var(--font-sm)); margin: 0; }

// Vorzeichen, Pfeil und Farbe; der Zusatz sagt, worauf sich die Zahl bezieht.
.day-change,
.period-change {
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  font-size: 0.9rem;
  white-space: nowrap;

  &.up { color: $health-ok; }
  &.down { color: $health-down; }
  &.flat { color: $color-muted; }

  .note { color: $color-muted; font-weight: 400; }
}
</style>
