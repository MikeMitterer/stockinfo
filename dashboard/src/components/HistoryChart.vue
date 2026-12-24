<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'
import {
  UxLineChart,
  UxRangeSelector,
  type ChartLine,
  type DateContext,
  type RangeOption,
} from '@mmit/ux-foundation/charts'

import { periodChangePct } from '../utils/changePct'
import { formatChartTime } from '../utils/datetime'
import { formatPrice, TWO_DECIMALS } from '../utils/numberFormat'
import type { RangeKey } from '../types'

/**
 * Der Kursverlauf eines Papiers.
 *
 * Diagramm, Achsen und Farben liefert das Fundament (`UxLineChart`). Hier
 * steht, welche Zeiträume es gibt und wie Kurs, Datum und Veränderung in der
 * Sprache der Oberfläche aussehen.
 */
const props = defineProps<{
  series: { x: number; y: number }[]
  currency: string | null
  symbol: string | null
  range: RangeKey
  loading: boolean
}>()

const emit = defineEmits<{
  (event: 'range-change', range: RangeKey): void
  (event: 'close'): void
}>()

const { t, locale } = useI18n()

const ranges = computed<RangeOption<RangeKey>[]>(() => [
  { value: 'intraday', label: t('chart.ranges.intraday') },
  { value: '1w', label: t('chart.ranges.oneWeek') },
  { value: '1m', label: t('chart.ranges.oneMonth') },
  { value: '3m', label: t('chart.ranges.threeMonths') },
  { value: '1y', label: t('chart.ranges.oneYear') },
  { value: 'max', label: t('chart.ranges.max') },
])

/*
 * Eine Linie braucht zwei Punkte, und einzelne Punkte zeichnet das Diagramm
 * nicht. Ein einzelner Kurs — bei jedem frisch aufgenommenen Papier — steht
 * deshalb als Text da statt in einem leeren Diagramm.
 */
const drawable = computed(() => (props.series.length > 1 ? props.series : []))

const lines = computed<ChartLine[]>(() => [{
  id: 'price',
  label: `${t('chart.priceLabel')}${props.currency ? ` (${props.currency})` : ''}`,
  points: drawable.value,
}])

// Prozentuale Veränderung erster → letzter Kurs im gewählten Zeitraum.
const changePct = computed(() => periodChangePct(props.series))

/** Formatiert eine Veränderung mit Vorzeichen, etwa „+2,34 %“. */
function percentText(value: number): string {
  return t('common.percent', {
    value: value.toLocaleString(locale.value, { ...TWO_DECIMALS, signDisplay: 'exceptZero' }),
  })
}

/*
 * Als `computed`, damit ein Sprachwechsel neue Funktionen ergibt: Daran
 * erkennt das Diagramm, dass es neu zeichnen muss.
 */
const formatters = computed(() => {
  const language = locale.value
  const intraday = props.range === 'intraday'
  return {
    value: (price: number) => formatPrice(price, language),
    date: (time: number, context: DateContext) =>
      formatChartTime(time, language, intraday, context === 'tooltip'),
  }
})

const emptyText = computed(() => {
  if (props.loading) return t('chart.loading')
  const [only] = props.series
  if (!only) return t('chart.empty')
  const price = formatters.value.value(only.y)
  return t('chart.single', {
    price: props.currency ? `${price} ${props.currency}` : price,
    time: formatters.value.date(only.x, 'tooltip'),
  })
})

// Pfeil zusätzlich zur Farbe — Farbe ist nie alleiniger Info-Träger.
const changeArrow = computed(() =>
  changePct.value === null || changePct.value === 0 ? '→' : changePct.value > 0 ? '▲' : '▼',
)
const changeClass = computed(() =>
  changePct.value === null || changePct.value === 0 ? 'flat' : changePct.value > 0 ? 'up' : 'down',
)
const changeText = computed(() =>
  changePct.value === null ? '' : percentText(changePct.value),
)

/** Was das Diagramm zeigt, in einem Satz — ein Canvas ist für Hilfstechnik stumm. */
const chartLabel = computed(() => {
  const named = {
    symbol: props.symbol ?? '',
    range: ranges.value.find((option) => option.value === props.range)?.label ?? '',
  }
  return changePct.value === null
    ? t('chart.canvasLabel', named)
    : t('chart.canvasLabelChange', { ...named, change: changeText.value })
})
</script>

<template>
  <section class="chart card">
    <header class="head">
      <h2>
        {{ t('chart.title') }}<span v-if="symbol" class="sym"> — {{ symbol }}</span>
      </h2>
      <div class="tools">
        <span
          v-if="changePct !== null"
          class="change"
          :class="changeClass"
          :title="t('chart.periodChange')"
        >
          {{ changeArrow }} {{ changeText }}
        </span>
        <UxRangeSelector
          :model-value="range"
          :options="ranges"
          :group-label="t('chart.rangeLabel')"
          @update:model-value="emit('range-change', $event)"
        />
        <NButton class="x" quaternary circle size="small" :title="t('chart.close')" @click="emit('close')">✕</NButton>
      </div>
    </header>
    <!-- Die Legende nennt die Währung; sie steht sonst nirgends im Dock. -->
    <UxLineChart
      :lines="lines"
      :format-value="formatters.value"
      :format-date="formatters.date"
      :format-percent="percentText"
      :change-label="t('chart.vsStart')"
      :chart-label="chartLabel"
      :empty-text="emptyText"
      percent-axis
      legend
    />
  </section>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.chart {
  // globale .card-Basis — kompakteres Padding wie die Assets-Tabelle
  padding: 1rem 1.1rem;
}

.head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 0.75rem;
  // 371px, Dock offen, gemessen: .head bleibt nowrap → .tools wird von der
  // Titel-Zeile in seine Content-Breite (261px Range allein) gezwungen, statt
  // auf den verfügbaren Platz (~204px) zu schrumpfen — „Max" ragt 13px über
  // den Viewport. .head muss selbst umbrechen, damit .tools bei Platzmangel
  // in eine eigene volle Zeile unter den Titel fällt (261px < 331px nutzbare
  // Breite dort passt wieder rein).
  flex-wrap: wrap;
  h2 { margin: 0; }
  .sym { color: $color-muted; font-weight: 400; font-family: $font-mono; }
  .tools { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }

  // %-Veränderung über den Zeitraum — Vorzeichen + Pfeil, Farbe fix/semantisch
  .change {
    font-family: $font-mono;
    font-variant-numeric: tabular-nums;
    font-weight: 700;
    font-size: 0.9rem;
    padding: 0.1rem 0.5rem;
    border-radius: $radius;
    white-space: nowrap;
    &.up { color: $health-ok; background: token(--status-ok, 0.15); }
    &.down { color: $health-down; background: token(--status-out, 0.15); }
    &.flat { color: $color-muted; background: $color-surface-2; }
  }
}
</style>
