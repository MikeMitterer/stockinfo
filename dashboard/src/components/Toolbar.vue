<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NInput } from 'naive-ui'

import { ACWI_SYMBOL, WORLD_SYMBOL } from '../utils/indexCatalog'
import InfoHint from './InfoHint.vue'

defineOptions({ name: 'AssetToolbar' })

/**
 * Die Leiste über der Assets-Tabelle: ein Papier hinzufügen.
 *
 * „Alle aktualisieren" stand hier einmal rechts daneben und ist in die
 * Kopfzeile gezogen — dorthin gehört die eine Handlung, die überall gilt, und
 * das obere rechte Eck des Inhalts bleibt damit frei für Meldungen.
 *
 * Bedienelemente kommen von Naive UI — kein nacktes `input` oder `button`
 * mehr. Die vorherige Fassung stylte ihr Feld selbst; nach dem Wegfall des
 * eigenen Farbsatzes blieb davon nur der Browser-Standard übrig, ein
 * eingelassener grauer Rahmen mitten in der Oberfläche.
 */
const { t } = useI18n()

const emit = defineEmits<{
  (event: 'add', identifier: string): void
}>()

defineProps<{ busy: boolean }>()

const identifier = ref<string>('')

/**
 * Was das Feld annimmt, je Art mit einem Beispiel zum Abschreiben.
 *
 * Kürzel wie die der MSCI-Indizes errät niemand; der Platzhalter hat nur für
 * eines Platz. Alles Weitere dazu steht auf der Hilfeseite, zu der das
 * Fragezeichen führt. Welche Eingaben ankommen, hängt an den eingestellten Quellen.
 */
const inputExamples = [
  { label: 'toolbar.inputIsin', example: 'IE00B3RBWM25' },
  { label: 'toolbar.inputSymbol', example: 'VGWL.DE' },
  { label: 'toolbar.inputPair', example: 'BTC-EUR' },
  { label: 'toolbar.inputIndexWorld', example: WORLD_SYMBOL },
  { label: 'toolbar.inputIndexAcwi', example: ACWI_SYMBOL },
]

function submit(): void {
  const value = identifier.value.trim()
  if (value) {
    emit('add', value)
    identifier.value = ''
  }
}
</script>

<template>
  <div class="toolbar">
    <form class="add" @submit.prevent="submit">
      <NInput
        v-model:value="identifier"
        class="add__field"
        :placeholder="t('toolbar.placeholder')"
        clearable
        @keyup.enter="submit"
      />
      <InfoHint :text="t('toolbar.inputHint')" more-tab="help">
        <dl class="input-examples">
          <template v-for="entry in inputExamples" :key="entry.label">
            <dt>{{ t(entry.label) }}</dt>
            <dd class="mono">{{ entry.example }}</dd>
          </template>
        </dl>
      </InfoHint>
      <NButton
        type="primary"
        attr-type="submit"
        :disabled="busy"
        :loading="busy"
      >
        {{ t('toolbar.add') }}
      </NButton>
    </form>
  </div>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.toolbar {
  margin-bottom: 1.1rem;

  /*
   * Feld und Knopf gehören zusammen und stehen links. Vorher zog sich die
   * Zeile über die volle Breite, weil rechts noch „Alle aktualisieren" saß —
   * ohne den Knopf bliebe sonst ein Eingabefeld von 1200 px für eine ISIN.
   */
  .add {
    @include row(0.5rem);
    max-width: 34rem;
  }

  .add__field { flex: 1; }
}

.input-examples {
  margin: 0;

  dt { color: $color-muted; }
  dd { margin: 0; }
  dd + dt { margin-top: 0.5rem; }
}
</style>
