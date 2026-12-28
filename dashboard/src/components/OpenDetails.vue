<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import DetailEditor from './DetailEditor.vue'
import { localizedLabel } from '../i18n/locales'
import type { DetailDefinition, DetailValue, InstrumentSummary, OverridePatch } from '../types'

/**
 * Die Einzelwerte eines Papiers samt Eingabe. Länder und Sektoren haben eigene
 * Reiter (`InstrumentDrilldown`); dort wird auch der Feldkatalog geladen.
 */
const props = defineProps<{
  item: InstrumentSummary
  /** Die Felder dieses Papiers, ohne Gewichtungen. */
  definitions: DetailDefinition[]
  loading?: boolean
  error?: string | null
  busy?: boolean
  fieldOptions?: Partial<Record<string, string[]>>
}>()
const emit = defineEmits<{ (event: 'commit', patch: OverridePatch): void }>()
const { t, locale } = useI18n()
// Welche Form ein Wert hat, sagt `kind` seiner Definition.
const singleValue = (name: string) => props.item.details[name] as DetailValue
</script>

<template>
  <div class="open-details">
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-else-if="loading">{{ t('details.loading') }}</p>
    <p v-else-if="definitions.length === 0">{{ t('details.empty') }}</p>
    <dl v-else class="open-details__fields">
      <div v-for="definition in definitions" :key="definition.name">
        <dt>{{ localizedLabel(definition, locale) }}</dt>
        <dd><DetailEditor :definition="definition" :value="singleValue(definition.name)" :busy="busy" :options="fieldOptions?.[definition.name]"
          :currency-options="fieldOptions?.fund_currency"
          @commit="emit('commit', { details: { [definition.name]: $event }, labels: { [definition.name]: localizedLabel(definition, locale) } })" /></dd>
      </div>
    </dl>
  </div>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.open-details__fields {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr));
  gap: var(--space-4); margin: 0;
}
dt {
  margin-bottom: var(--space-2);
  color: $color-muted;
  font-size: var(--font-xs);
  font-weight: 500;
}
dd { margin: 0; }
</style>
