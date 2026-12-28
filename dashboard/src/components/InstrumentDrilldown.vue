<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { UxSettingsTabs, type SettingsTabItem } from '@mmit/ux-foundation'

import HistoryChart from './HistoryChart.vue'
import InfoHint from './InfoHint.vue'
import OpenDetails from './OpenDetails.vue'
import WeightList from './WeightList.vue'
import { useDaily } from '../composables/useDaily'
import { useFieldCatalog } from '../composables/useFieldCatalog'
import { localizedLabel } from '../i18n/locales'
import { refOf } from '../types'
import type { DetailValue, InstrumentSummary, OverridePatch, RangeKey, WeightShare } from '../types'
import { formatDateTime } from '../utils/datetime'

/**
 * Der aufgeklappte Bereich unter einem Asset, in Tabelle und Kartenliste
 * derselbe: Kursverlauf, Zusatzinfos und je Gewichtung (Länder, Sektoren) ein
 * Reiter, sofern das Papier eine hat.
 *
 * Reiter und Handy-Auswahl kommen aus dem Fundament (`UxSettingsTabs`), wie
 * auf der Einstellungsseite. Es hält nur den offenen Reiter im Dokument;
 * Zeitraum und Kurse liegen deshalb hier, sonst wären sie nach einem Wechsel weg.
 *
 * Die Herkunft (Quelle, Zeitpunkt, Erklärung) steht unter den Zusatzinfos und
 * Gewichtungen als schmale Fußzeile. Die allgemeine Erklärung — woher die Daten
 * kommen, dass sich nur ergänzen lässt, was die Quelle nicht liefert — sitzt im
 * Hinweis hinter dem Zeitstempel statt als Dauertext.
 */
const props = defineProps<{
  item: InstrumentSummary
  /** Solange gespeichert wird, nichts anfassen. */
  busy?: boolean
  /** Vorschläge je Textfeld — einmal weiter oben (in `AppDashboard.vue`) gebildet. */
  fieldOptions?: Partial<Record<string, string[]>>
}>()

const emit = defineEmits<{
  (event: 'commit', patch: OverridePatch): void
}>()

const { t, locale } = useI18n()

const { daily, loading: dailyLoading, error: dailyError, load: loadDaily } = useDaily()
const range = ref<RangeKey>('1m')

function loadChart(): void {
  void loadDaily(refOf(props.item), range.value)
}

function onRangeChange(next: RangeKey): void {
  range.value = next
  loadChart()
}

// Jedes Laden der Liste bringt neue Objekte, auch nach einer gespeicherten
// Kennzahl. Neue Schlusskurse kann es nur mit einem neuen Kurs geben; nach
// einem Fehlschlag, etwa einem Ausfall des Backends, ist die Liste der Anlass
// für den nächsten Versuch.
watch(() => props.item, (item, previous) => {
  if (dailyError.value !== null || item.latest_quote_time !== previous.latest_quote_time) loadChart()
})

const { definitions, loading: catalogLoading, error: catalogError, load: loadCatalog } = useFieldCatalog()
const fields = computed(() => definitions.value.filter((definition) =>
  Object.hasOwn(props.item.details, definition.name),
))
const singleFields = computed(() => fields.value.filter((definition) => definition.kind !== 'weights'))

/** Nur Gewichtungen mit Einträgen; ohne sie gibt es keinen Reiter. */
const weightings = computed(() => fields.value
  .filter((definition) => definition.kind === 'weights')
  .map((definition) => ({
    name: definition.name,
    label: localizedLabel(definition, locale.value),
    value: props.item.details[definition.name] as DetailValue<WeightShare[]>,
  }))
  .filter((weighting) => (weighting.value.value ?? []).length > 0))

const tabs = computed<SettingsTabItem[]>(() => [
  { key: 'history', label: t('drilldown.tabHistory') },
  { key: 'info', label: t('drilldown.tabInfo') },
  ...weightings.value.map(({ name, label }) => ({ key: name, label })),
])
const pickedTab = ref('history')
/** Fällt der Reiter einer Gewichtung weg, steht wieder der Kursverlauf da. */
const activeTab = computed(() => tabs.value.some(({ key }) => key === pickedTab.value) ? pickedTab.value : 'history')

// Schon beim Aufbau, nicht erst nach dem Einhängen: `loading` steht dann beim
// ersten Rendern, und „keine Felder" blitzt nicht kurz auf.
loadChart()
void loadCatalog()

/** StockInfos eigene Berechnung (`app/calculated_metrics.py`), kein Plugin aus `sources.yaml`. */
const calculatedSource = 'calculated'

/** Die sichtbaren Quellenwerte, aus denen die Fußzeile Herkunft und Stand bildet. */
const providerValues = computed(() => Object.values(props.item.details)
  .filter((value) => value.origin === 'provider' && value.source))

/**
 * Stand: der letzte Metadatenabruf, sonst der jüngste Stand der angezeigten
 * Quellenwerte. Bei einer Aktie gibt es keinen Metadatenabruf; ihre berechnete
 * Volatilität trägt das Datum des letzten Schlusskurses.
 */
const fetchedAt = computed(() => {
  const latest = props.item.meta_fetched_at ?? providerValues.value
    .map((value) => value.as_of)
    .filter((asOf): asOf is string => Boolean(asOf))
    .sort()
    .at(-1)
  return latest ? formatDateTime(latest, locale.value) : null
})

/** Die Fußzeile fasst die Herkunft der sichtbaren Quellenwerte zusammen. */
const detailSources = computed(() => [...new Set(providerValues.value.map((value) =>
  value.source === calculatedSource ? t('drilldown.sourceCalculated') : value.source,
))].sort().join(' + '))
</script>

<template>
  <div class="drilldown">
    <UxSettingsTabs
      :tab="activeTab"
      :tabs="tabs"
      :select-label="t('drilldown.tabsLabel', { name: item.name })"
      @update:tab="pickedTab = $event"
    >
      <template #history>
        <HistoryChart
          :instrument="item"
          :daily="daily"
          :range="range"
          :loading="dailyLoading"
          :error="dailyError"
          @range-change="onRangeChange"
        />
      </template>
      <template #info>
        <OpenDetails
          :item="item"
          :definitions="singleFields"
          :loading="catalogLoading"
          :error="catalogError"
          :busy="busy"
          :field-options="fieldOptions"
          @commit="emit('commit', $event)"
        />
      </template>
      <template v-for="weighting in weightings" :key="weighting.name" #[weighting.name]>
        <WeightList :field="weighting.name" :value="weighting.value" />
      </template>
    </UxSettingsTabs>

    <div v-if="activeTab !== 'history'" class="drilldown__source">
      <!--
        Zuerst wer, dann wann: Ohne Absender ist der Zeitstempel eine Zahl ohne
        Aussage. Der Name kommt aus der Antwort und nennt die Quelle, die
        tatsächlich geliefert hat — im Online-Profil etwa `justetf`, im
        CSV-Profil `metadata-file`. Er wird hier **nicht** gedeutet: Welche
        Namen es gibt, entscheidet `sources.yaml`. Einzige Ausnahme ist
        StockInfos eigene Berechnung `calculated`; sie ist kein Plugin und
        erscheint deshalb übersetzt.
      -->
      <p v-if="detailSources" class="drilldown__fetched">
        {{ t('drilldown.source') }}: <span class="mono">{{ detailSources }}</span>
      </p>
      <!--
        Der Absatz steht immer, auch ohne Zeitstempel: Er trägt das
        Fragezeichen, und gerade wer einen leeren Detailbereich vor sich hat, will
        wissen, woher hier etwas herkommen soll. Ohne Zeitstempel bleibt nur
        der Hinweis übrig.
      -->
      <p class="drilldown__fetched">
        <template v-if="fetchedAt"
          >{{ t('drilldown.fetchedAt') }}: <span class="mono">{{ fetchedAt }}</span>
        </template>
        <InfoHint :text="t('drilldown.explain')" icon="info" />
      </p>
    </div>
  </div>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

/*
 * Einspaltig gestapelt: Die Reiter bekommen die ganze Breite, die Herkunft
 * folgt darunter als schmale Fußzeile. Den seitlichen Abstand gibt die Zelle
 * oder die Karte, in der der Bereich steht.
 */
.drilldown {
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  padding: var(--space-3) 0;
}

// Schmale Fußzeile, per feiner Linie von den Feldern abgesetzt.
.drilldown__source {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  max-width: 72ch;
  padding-top: var(--space-3);
  border-top: 1px solid token(--border-default, 0.55);
  font-size: var(--font-sm);
  color: $color-muted;
}

/*
 * Kleiner und leiser als der Rest der Fußzeile: Herkunft und Zeitstempel sind
 * Beleg, nicht Inhalt — man sucht sie, wenn eine Zahl fragwürdig aussieht, und
 * überliest sie sonst. Der Befund darunter (`__explain`) behält die volle
 * Größe: Er sagt, warum ein Feld leer ist, und das ist keine Fußnote.
 */
.drilldown__fetched {
  margin: 0;
  font-size: var(--font-xs);
  opacity: 0.8;
}

/*
 * Abstand zum Zeitstempel davor. Ohne ihn klebt der Auslöser an der Zahl: Er
 * ist ein runder Kasten von 16 px neben Text von 12 px und braucht mehr Luft
 * als ein Buchstabe. Gemessen war die Lücke vorher 0 px — das Leerzeichen aus
 * dem Markup fällt beim Übersetzen weg.
 *
 * `:deep()` ist hier **nötig**, nicht bequem: Das Scope-Merkmal einer
 * Komponente landet nur am **Wurzelknoten** ihrer direkten Kinder. Der Auslöser
 * steckt zwei Ebenen tiefer (`InfoHint` → `UxInfoHint` → `NTooltip`-Slot) und
 * trägt es deshalb nicht — eine gewöhnliche Regel greift dort nie. Beim Pfeil
 * daneben geht es ohne, weil dessen Wurzel selbst das `svg` ist.
 *
 * Der Abstand gehört hierher und nicht ins Fundament: Wie eng es zugeht, weiß
 * nur die Umgebung.
 */
.drilldown__fetched :deep(.ux-hint__trigger) {
  margin-left: 0.4rem;

  /*
   * Optische Korrektur nach oben. Rechnerisch sitzt der Auslöser mittig — der
   * Kasten war 0,7 px von der Textmitte entfernt —, er **wirkt** aber zu tief.
   * Der Grund ist `vertical-align: middle`: Es richtet an der Grundlinie plus
   * halber x-Höhe aus, und diese Zeile besteht aus **Ziffern**. Die stehen auf
   * Versalhöhe, also deutlich über der x-Höhe; ihre optische Mitte liegt damit
   * höher als die Bezugslinie.
   *
   * Zwei Pixel, mit Augen bestimmt und nicht gerechnet: Bei einem Pixel blieb
   * der Rest sichtbar. Eine feste Verschiebung ist hier gefahrlos, anders als
   * beim Pfeil — der Kreis dreht sich nicht.
   */
  position: relative;
  top: -2px;
}
</style>
