<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NAlert, NButton, NInput, NRadio, NRadioButton, NRadioGroup, NSelect } from 'naive-ui'

import {
  availabilityOf,
  CUSTOM_INDEX,
  INDEX_CURRENCIES,
  INDEX_VARIANTS,
  MSCI_INDEXES,
  msciSymbol,
  seriesOptions,
  type Availability,
  type IndexCurrency,
  type IndexVariant,
  type SeriesOption,
} from '../utils/indexCatalog'
import { formatDateTime } from '../utils/datetime'
import CopyButton from './CopyButton.vue'

/**
 * Stellt das Kürzel eines MSCI-Index zusammen: Index, Währung, Variante.
 *
 * Jede Auswahl bleibt möglich, auch eine ohne Kurse — die Meldung darunter
 * sagt es und bietet die Kombinationen mit langer Kursreihe zum Anklicken an.
 */
const { t, locale } = useI18n()

const code = ref<string>(MSCI_INDEXES[0].code)
const ownNumber = ref('')
const currency = ref<IndexCurrency>('USD')
const variant = ref<IndexVariant>('STRD')

const indexOptions = computed(() => [
  ...MSCI_INDEXES.map((index) => ({ value: index.code, label: `${index.name} · ${index.code}` })),
  { value: CUSTOM_INDEX, label: t('indexHelp.ownNumber') },
])

const isCustom = computed(() => code.value === CUSTOM_INDEX)
const number = computed(() => (isCustom.value ? ownNumber.value : code.value))
// Über die Nummer, nicht über die Auswahl: Auch von Hand eingegeben ist sie gemessen.
const index = computed(() => MSCI_INDEXES.find((entry) => entry.code === number.value))
const symbol = computed(() =>
  number.value ? msciSymbol(number.value, currency.value, variant.value) : null,
)

const availability = computed(() => availabilityOf(index.value, currency.value, variant.value))
const suggestions = computed(() => (index.value ? seriesOptions(index.value) : []))

const alertTypes: Record<Availability['kind'], 'success' | 'warning' | 'error' | 'info'> = {
  series: 'success',
  quote: 'warning',
  none: 'error',
  unknown: 'info',
}

const statusText = computed(() => {
  const found = availability.value
  return found.kind === 'series'
    ? t('indexHelp.status.series', { date: formatDateTime(found.since, locale.value) })
    : t(`indexHelp.status.${found.kind}`)
})

/** Die Teile des Kürzels mit ihrer Bedeutung, in der Reihenfolge des Kürzels. */
const parts = computed(() => [
  { part: '^', meaning: t('indexHelp.parts.caret') },
  {
    part: number.value,
    meaning: index.value
      ? t('indexHelp.parts.number', { name: index.value.name })
      : t('indexHelp.parts.ownNumber'),
  },
  { part: currency.value, meaning: t('indexHelp.parts.currency') },
  {
    part: variant.value,
    meaning: `${t(`indexHelp.variants.${variant.value}.name`)}: ${t(`indexHelp.variants.${variant.value}.text`)}`,
  },
])

const resultRef = ref<HTMLElement | null>(null)

/** Übernimmt einen Vorschlag; sein Knopf verschwindet, der Fokus bleibt beim Ergebnis. */
function apply(option: SeriesOption): void {
  currency.value = option.currency
  variant.value = option.variant
  resultRef.value?.focus({ preventScroll: true })
}

function isDigits(value: string): boolean {
  return /^\d*$/.test(value)
}
</script>

<template>
  <div class="index-builder">
    <div class="index-builder__choices">
      <div class="index-builder__field">
        <span class="index-builder__label">{{ t('indexHelp.index') }}</span>
        <NSelect v-model:value="code" filterable :options="indexOptions"
          :input-props="{ 'aria-label': t('indexHelp.index') }" />
        <NInput v-if="isCustom" v-model:value="ownNumber" class="index-builder__number"
          :allow-input="isDigits" :placeholder="t('indexHelp.ownNumberPlaceholder')"
          :input-props="{ 'aria-label': t('indexHelp.ownNumber'), inputmode: 'numeric' }" />
      </div>

      <div class="index-builder__field">
        <span class="index-builder__label">{{ t('indexHelp.currency') }}</span>
        <NRadioGroup v-model:value="currency" name="index-currency" :aria-label="t('indexHelp.currency')">
          <NRadioButton v-for="entry in INDEX_CURRENCIES" :key="entry" :value="entry" :label="entry" />
        </NRadioGroup>
      </div>

      <div class="index-builder__field">
        <span class="index-builder__label">{{ t('indexHelp.variant') }}</span>
        <NRadioGroup v-model:value="variant" name="index-variant" class="index-builder__variants"
          :aria-label="t('indexHelp.variant')">
          <NRadio v-for="entry in INDEX_VARIANTS" :key="entry" :value="entry">
            <strong>{{ t(`indexHelp.variants.${entry}.name`) }}</strong>
            <span class="mono">&nbsp;{{ entry }}</span>
            <span class="index-builder__note">{{ t(`indexHelp.variants.${entry}.text`) }}</span>
          </NRadio>
        </NRadioGroup>
      </div>
    </div>

    <div ref="resultRef" class="index-builder__result" tabindex="-1">
      <span class="index-builder__label">{{ t('indexHelp.result') }}</span>
      <p v-if="!symbol" class="index-builder__note">{{ t('indexHelp.numberMissing') }}</p>
      <template v-else>
        <div class="index-builder__symbol-row">
          <code class="index-builder__symbol mono">{{ symbol }}</code>
          <CopyButton :text="symbol" />
        </div>

        <NAlert class="index-builder__status" :type="alertTypes[availability.kind]">{{ statusText }}</NAlert>

        <template v-if="index && availability.kind !== 'series'">
          <p v-if="!suggestions.length" class="index-builder__note">{{ t('indexHelp.noSeries') }}</p>
          <div v-else class="index-builder__suggestions">
            <span class="index-builder__note">{{ t('indexHelp.seriesFor') }}</span>
            <NButton v-for="option in suggestions" :key="`${option.currency}-${option.variant}`"
              class="index-builder__suggestion" size="small" @click="apply(option)">
              {{ option.currency }} · {{ t(`indexHelp.variants.${option.variant}.name`) }}
            </NButton>
          </div>
        </template>

        <dl class="index-builder__parts">
          <template v-for="(entry, position) in parts" :key="position">
            <dt class="mono">{{ entry.part }}</dt>
            <dd>{{ entry.meaning }}</dd>
          </template>
        </dl>
      </template>
    </div>
  </div>
</template>

<style scoped lang="scss">
.index-builder {
  display: grid;
  gap: var(--space-6);

  @include up(md) { grid-template-columns: 1fr 1fr; }

  &__choices, &__result { @include stack(var(--space-4)); min-width: 0; }
  &__field { @include stack; }
  &__label { font-weight: 600; }
  &__note { @include muted(var(--font-sm)); margin: 0; }
  &__variants { @include stack; }
  &__variants &__note { display: block; }

  &__symbol-row { @include row; flex-wrap: wrap; }
  &__symbol { font-size: var(--font-lg); font-weight: 600; user-select: all; }
  &__suggestions { @include row; flex-wrap: wrap; }

  &__parts {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: var(--space-1) var(--space-4);
    margin: 0;

    dt { color: token(--accent); }
    dd { margin: 0; }
  }
}
</style>
