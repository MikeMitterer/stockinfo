<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import DetailEditor from './DetailEditor.vue'
import WeightList from './WeightList.vue'
import { useFieldCatalog } from '../composables/useFieldCatalog'
import { localizedLabel } from '../i18n/locales'
import type { DetailValue, InstrumentSummary, OverridePatch, WeightShare } from '../types'

const props = defineProps<{ item: InstrumentSummary; busy?: boolean; fieldOptions?: Partial<Record<string, string[]>> }>()
const emit = defineEmits<{ (event: 'commit', patch: OverridePatch): void }>()
const { t, locale } = useI18n()
const { definitions, loading, error, load } = useFieldCatalog()
const fields = computed(() => definitions.value.filter((definition) =>
  Object.hasOwn(props.item.details ?? {}, definition.name),
))
/** Einzelwerte zuerst; die Gewichtungen folgen als eigene Reihe darunter. */
const singleFields = computed(() => fields.value.filter((definition) => definition.kind !== 'weights'))
const weightFields = computed(() => fields.value.filter((definition) => definition.kind === 'weights'))
// Welche Form ein Wert hat, sagt `kind` seiner Definition.
const singleValue = (name: string) => props.item.details[name] as DetailValue
const weightValue = (name: string) => props.item.details[name] as DetailValue<WeightShare[]>
// Schon beim Aufbau, nicht erst nach dem Einhängen: `loading` steht dann beim
// ersten Rendern, und „keine Felder" blitzt nicht kurz auf.
void load()
</script>

<template>
  <div class="open-details">
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-else-if="loading">{{ t('details.loading') }}</p>
    <p v-else-if="fields.length === 0">{{ t('details.empty') }}</p>
    <template v-else>
      <dl v-if="singleFields.length > 0" class="open-details__fields">
        <div v-for="definition in singleFields" :key="definition.name">
          <dt>{{ localizedLabel(definition, locale) }}</dt>
          <dd><DetailEditor :definition="definition" :value="singleValue(definition.name)" :busy="busy" :options="fieldOptions?.[definition.name]"
            :currency-options="fieldOptions?.fund_currency"
            @commit="emit('commit', { details: { [definition.name]: $event }, labels: { [definition.name]: localizedLabel(definition, locale) } })" /></dd>
        </div>
      </dl>
      <dl v-if="weightFields.length > 0" class="open-details__fields open-details__fields--weights">
        <WeightList v-for="definition in weightFields" :key="definition.name" :field="definition.name"
          :label="localizedLabel(definition, locale)" :value="weightValue(definition.name)" />
      </dl>
    </template>
  </div>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.open-details__fields {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 18rem), 1fr));
  gap: var(--space-4); margin: 0;
}
// Gewichtungen sind Listen: höchstens zwei nebeneinander, sonst liegen Name und
// Anteil auf einem breiten Bildschirm weit auseinander.
.open-details__fields--weights {
  max-width: 48rem;
  gap: var(--space-4) var(--space-6);
}
.open-details__fields + .open-details__fields--weights { margin-top: var(--space-4); }
dt {
  margin-bottom: var(--space-2);
  color: $color-muted;
  font-size: var(--font-xs);
  font-weight: 500;
}
dd { margin: 0; }
</style>
