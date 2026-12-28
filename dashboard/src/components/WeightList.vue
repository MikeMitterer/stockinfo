<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { DetailValue, WeightShare } from '../types'
import { formatDateTime } from '../utils/datetime'
import { formatTwoDecimals } from '../utils/numberFormat'
import { weightLabel } from '../utils/weightNames'

/**
 * Eine Gewichtung im Detailbereich, etwa die Länder eines ETF. Ihr Name steht
 * am Reiter darüber.
 *
 * Die Quelle nennt nur die größten Anteile. Der Rest auf 100 Prozent steht als
 * „Übrige“ darunter, damit niemand die Liste für vollständig hält.
 */
const props = defineProps<{
  /** Name des Detailfelds; er bestimmt, wie die Einträge übersetzt werden. */
  field: string
  value: DetailValue<WeightShare[]>
}>()

const { t, locale } = useI18n()

/** Kleiner ist nur Rundung und keine Zeile wert. */
const SMALLEST_REMAINDER = 0.05

const rows = computed(() => {
  const shares = (props.value.value ?? []).map((share) => ({
    key: share.name,
    name: weightLabel(props.field, share.name, locale.value),
    percentage: share.percentage,
    isRemainder: false,
  }))
  const remainder = 100 - shares.reduce((sum, share) => sum + share.percentage, 0)
  return remainder >= SMALLEST_REMAINDER
    ? [...shares, { key: '', name: t('weights.remainder'), percentage: remainder, isRemainder: true }]
    : shares
})

const asOf = computed(() => {
  if (!props.value.as_of) return null
  const key = props.value.origin === 'manual' ? 'weights.ownAsOf' : 'weights.asOf'
  return t(key, { date: formatDateTime(props.value.as_of, locale.value) })
})
</script>

<template>
  <div class="weights">
    <p v-if="asOf" class="weights__as-of">{{ asOf }}</p>
    <ul class="weights__rows">
      <li v-for="row in rows" :key="row.key" class="weights__row" :class="{ 'weights__row--remainder': row.isRemainder }">
        <span>{{ row.name }}</span>
        <span class="weights__share mono">{{ t('common.percent', { value: formatTwoDecimals(row.percentage, locale) }) }}</span>
        <!-- Der Balken wiederholt nur die Zahl daneben. -->
        <span class="weights__track" aria-hidden="true">
          <span class="weights__bar" :style="{ width: `${Math.min(row.percentage, 100)}%` }" />
        </span>
      </li>
    </ul>
  </div>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

// Auf einem breiten Bildschirm lägen Name und Anteil sonst weit auseinander.
.weights { max-width: 32rem; }

.weights__as-of {
  margin: 0 0 var(--space-3);
  color: $color-muted;
  font-size: var(--font-xs);
}

.weights__rows {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}

.weights__row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: var(--space-1) var(--space-3);
}

.weights__row--remainder { color: $color-muted; }

.weights__share { font-variant-numeric: tabular-nums; }

.weights__track {
  grid-column: 1 / -1;
  height: 4px;
  overflow: hidden;
  border-radius: 2px;
  background: token(--border-default, 0.4);
}

.weights__bar {
  display: block;
  height: 100%;
  border-radius: 2px;
  background: $color-accent;

  .weights__row--remainder & { background: $color-muted; }
}
</style>
