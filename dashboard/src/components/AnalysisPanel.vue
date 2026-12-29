<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NAlert, NButton, NInput, NSelect } from 'naive-ui'

import { isIsin } from '../api/paths'
import { errorDetailText } from '../api/reason'
import { useAnalysis } from '../composables/useAnalysis'
import { useSources } from '../composables/useSources'
import { refOf } from '../types'
import type { AnalyzeStage, InstrumentRef, InstrumentSummary } from '../types'
import { instrumentTypeLabel } from '../utils/instrumentTypes'
import { TWO_DECIMALS } from '../utils/numberFormat'

const props = defineProps<{ instruments: InstrumentSummary[] }>()

const { t, n } = useI18n()
const { result, loading, error, analyze } = useAnalysis()
const { sources, load: loadSources } = useSources()
// Beim Öffnen der Seite, nicht nur beim Start: Eine Quelle kann zwischendurch ausfallen.
onMounted(loadSources)

/**
 * Die gewählte Zeile — **`null`, nicht `''`**.
 *
 * Naive zeigt den Platzhalter nur, solange kein Wert gesetzt ist; ein
 * Leerstring *ist* einer. Er ließe das Feld leer und beschriftungslos
 * erscheinen, mit einem Löschsymbol für eine Auswahl, die es nicht gibt.
 */
const selectedSymbol = ref<string | null>(null)
const freeInput = ref<string>('')

// Freitext hat Vorrang; sonst das gewählte Listen-Instrument.
const target = computed<InstrumentRef | null>(() => {
  const raw = freeInput.value.trim()
  if (raw) {
    return isIsin(raw.toUpperCase())
      ? { isin: raw.toUpperCase(), symbol: raw }
      : { isin: null, symbol: raw }
  }
  const found = props.instruments.find(
    (instrument) => instrument.symbol === selectedSymbol.value,
  )
  return found ? refOf(found) : null
})

async function run(): Promise<void> {
  if (target.value) await analyze(target.value)
}

/**
 * Quellen aus `sources.yaml`, die nicht arbeiten. In der Messung fehlen sie,
 * weil die Kette sie nicht fragt; ohne diese Liste sähe es aus, als wären sie
 * gar nicht eingetragen. Gleicher Grund in mehreren Rollen: ein Eintrag.
 */
const unusableSources = computed(() => {
  const found = new Map<string, { key: string; name: string; reason: string; roles: string[] }>()
  for (const { name, role, configured, reason } of sources.value?.sources ?? []) {
    if (configured || !reason) continue
    const text = errorDetailText(reason)
    const key = `${name}/${text}`
    const entry = found.get(key) ?? { key, name, reason: text, roles: [] }
    entry.roles.push(t(`analysis.role.${role}`))
    found.set(key, entry)
  }
  return [...found.values()]
})

/**
 * Der Zusatz hinter dem Status — **hier** entsteht der Satz, nicht im Server.
 *
 * Die Nutzlast trägt Werte; `detail` dagegen ist Freitext aus der Kette und
 * bleibt unübersetzt.
 */
function note(stage: AnalyzeStage): string | null {
  // `typeof`, nicht `!== null`: Ein fehlendes Feld ist `undefined` und damit
  // ungleich `null` — es nähme sonst diesen Zweig mit leerer Zahl.
  if (typeof stage.rows === 'number') return t('analysis.rows', stage.rows, { named: { count: stage.rows } })
  if (stage.instrument_type) return t('analysis.unsupported', { type: instrumentTypeLabel(stage.instrument_type) })
  return stage.detail
}

/** Auswahlliste für Naive: Wert ist das Symbol, Beschriftung nennt den Namen. */
const instrumentOptions = computed(() =>
  props.instruments.map((instrument) => ({
    value: instrument.symbol,
    label: `${instrument.symbol} — ${instrument.name}`,
  })),
)
</script>

<template>
  <section class="analysis card">
    <h2>{{ t('analysis.title') }}</h2>
    <p class="hint">{{ t('analysis.hint') }}</p>

    <div class="controls">
      <NSelect
        v-model:value="selectedSymbol"
        class="controls__pick"
        :options="instrumentOptions"
        :placeholder="t('analysis.pickInstrument')"
        :aria-label="t('analysis.pickInstrument')"
        clearable
      />
      <NInput
        v-model:value="freeInput"
        class="controls__free"
        :placeholder="t('analysis.placeholder')"
        :aria-label="t('analysis.orEnter')"
        @keyup.enter="run"
      />
      <NButton
        type="primary"
        :disabled="loading || !target"
        :loading="loading"
        @click="run"
      >
        {{ loading ? t('analysis.running') : t('analysis.run') }}
      </NButton>
    </div>

    <p v-if="error" class="err">{{ error }}</p>

    <table v-if="result" class="data-table mono">
      <thead>
        <tr>
          <th>{{ t('analysis.colRole') }}</th>
          <th>{{ t('analysis.colSource') }}</th>
          <th class="num">{{ t('analysis.colSeconds') }}</th>
          <th>{{ t('analysis.colStatus') }}</th>
        </tr>
      </thead>
      <tbody>
        <!--
          Die Rolle wird übersetzt, der Quellenname nicht: Er steht so in
          `sources.yaml`, und ein übersetzter Name wäre in keiner Datei zu
          finden.
        -->
        <tr v-for="s in result.stages" :key="`${s.role}/${s.source}`" :class="s.status">
          <td>{{ t(`analysis.role.${s.role}`) }}</td>
          <td>{{ s.source }}</td>
          <td class="num">{{ t('analysis.seconds', { value: n(s.seconds, TWO_DECIMALS) }) }}</td>
          <td>
            {{ t(`analysis.status.${s.status}`) }}<span v-if="note(s)"> · {{ note(s) }}</span>
          </td>
        </tr>
        <tr class="total">
          <td>{{ t('analysis.total') }}</td>
          <td></td>
          <td class="num">{{ t('analysis.seconds', { value: n(result.total, TWO_DECIMALS) }) }}</td>
          <td></td>
        </tr>
      </tbody>
    </table>
    <p v-else class="hint">{{ t('analysis.empty') }}</p>
    <!--
      Den Text eines Fehlers nennt der Server nur im Protokoll, weil darin eine
      Adresse samt Schlüssel stehen kann. Unter der Tabelle statt in der Zeile:
      Dort zöge der Satz sie am Handy über den Rand.
    -->
    <p v-if="result?.stages.some((stage) => stage.status === 'error')" class="hint failed">
      {{ t('analysis.failed') }}
    </p>

    <NAlert
      v-if="unusableSources.length"
      class="unusable"
      type="warning"
      :bordered="false"
      :title="t('analysis.unusable')"
    >
      <ul>
        <li v-for="entry in unusableSources" :key="entry.key">
          <strong>{{ entry.name }}</strong> ({{ entry.roles.join(', ') }}): {{ entry.reason }}
        </li>
      </ul>
    </NAlert>
  </section>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.analysis {
  .controls { display: flex; gap: 0.6rem; flex-wrap: wrap; margin-bottom: 1rem; }
  .err { color: $color-danger; margin: 0.5rem 0; }
  .num { text-align: right; }
  tr.error td { color: $color-danger; }
  tr.total td { font-weight: 700; border-top: 2px solid $color-border; }
  .failed { margin: 0.75rem 0 0; }
  .unusable { margin-top: 1rem; }
  .unusable ul { margin: 0; padding-left: 1.1rem; }
  // Ein Dateipfad im Satz einer Quelle hat keine Umbruchstelle.
  .unusable li { overflow-wrap: anywhere; }
}
</style>
