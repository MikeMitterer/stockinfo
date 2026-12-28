<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { I18nT, useI18n } from 'vue-i18n'
import { UxAppShell, UxConfirmDialog, UxTopProgress, useMinimumDuration, useNotifier } from '@mmit/ux-foundation'

import AnalysisPanel from './AnalysisPanel.vue'
import AppHeader from './AppHeader.vue'
import ExchangesPanel from './ExchangesPanel.vue'
import FxPanel from './FxPanel.vue'
import HistoryChart from './HistoryChart.vue'
import IndexHelpPanel from './IndexHelpPanel.vue'
import InstrumentsTable from './InstrumentsTable.vue'
import JsonModal from './JsonModal.vue'
import SettingsPanel from './SettingsPanel.vue'
import StatusBar from './StatusBar.vue'
import Toolbar from './Toolbar.vue'
import { useBackendState, useOwnFailure } from '../composables/useBackendState'
import { useCollapsedGroups } from '../composables/useCollapsedGroups'
import { useDaily } from '../composables/useDaily'
import { useLastShown } from '../composables/useDialog'
import { useEnvironment } from '../composables/useEnvironment'
import { useExchanges } from '../composables/useExchanges'
import { useHashTab } from '../composables/useHashTab'
import { useHistory } from '../composables/useHistory'
import { useInstrumentActions } from '../composables/useInstrumentActions'
import { useInstruments } from '../composables/useInstruments'
import { useOverrides } from '../composables/useOverrides'
import { useRefresh } from '../composables/useRefresh'
import { useSources } from '../composables/useSources'
import { refOf } from '../types'
import type { OverridePatch, InstrumentSummary, RangeKey } from '../types'
import { currenciesFromExchanges } from '../utils/currencies'
import { buildFieldOptions } from '../utils/fieldOptions'

/**
 * Der eigentliche Inhalt des Dashboards.
 *
 * Getrennt von `App.vue`, weil `useNotifier()` einen `NNotificationProvider`
 * **über** sich braucht — in derselben Komponente, die den Provider erst im
 * Template aufspannt, findet `useNotification()` ihn nicht. `App.vue` ist
 * damit der Rahmen (Theme-Brücke, Provider), diese Komponente der Inhalt.
 */

const { t } = useI18n()

const { env, load: loadEnv } = useEnvironment()
const { quoteChain, load: loadSources } = useSources()
const { data: exchanges, loading: exchangesLoading, error: exchangesError, load: loadExchanges } = useExchanges()
const fxCurrencies = computed(() => currenciesFromExchanges(exchanges.value))
const { instruments, load: loadInstruments, error: instrumentsError } = useInstruments()
const { expand: expandGroup } = useCollapsedGroups()
/**
 * Vorschlagslisten des Detailbereichs (Task 8) — einmal hier gebildet, nicht in
 * jeder Tabellen- oder Kartenzeile neu: Bei zwanzig Zeilen wäre das sonst
 * zwanzigmal dieselbe Ableitung aus Instrumentenliste und Börsentabelle.
 */
const metricFieldOptions = computed(() => buildFieldOptions(instruments.value, exchanges.value))
const {
  load: loadHistory,
  loading: historyLoading,
  clear: clearHistory,
  error: historyError,
  points,
} = useHistory()
const {
  load: loadDaily,
  loading: dailyLoading,
  clear: clearDaily,
  error: dailyError,
  daily,
} = useDaily()
const { refreshing, trigger, error: refreshError } = useRefresh()
const { busy, add, confirmAdd, cancelAdd, pendingIntake, refreshOne, remove, setIsin, error: actionsError } = useInstrumentActions()
const { saving: savingSymbol, save: saveOverrides, error: overridesError } = useOverrides()
const health = useBackendState()

const { tab: activeTab, settingsTab } = useHashTab()
const selectedItem = ref<InstrumentSummary | null>(null)
const selectedRange = ref<RangeKey>('intraday')
const refreshingSymbol = ref<string | null>(null)
const jsonItem = ref<InstrumentSummary | null>(null)
const pendingRemoval = ref<InstrumentSummary | null>(null)

// Den Inhalt der Rückfragen bis zum Ende der Ausblendung behalten.
const shownRemoval = useLastShown(() => pendingRemoval.value)
const shownIntake = useLastShown(() => pendingIntake.value)

const selectedSymbol = computed(() => selectedItem.value?.symbol ?? null)
const selectedCurrency = computed(() => selectedItem.value?.latest_currency ?? null)
const chartLoading = computed(() => historyLoading.value || dailyLoading.value)

/*
 * Fehler aller Composables als Toast — nicht als Banner im Textfluss: Eine
 * Meldung zwischen Kopf und Tabelle schiebt beim Erscheinen alles nach unten,
 * und man klickt daneben.
 *
 * Die Anzeigedauer ist fest `0` — Fehler bleiben stehen, bis sie weggeklickt
 * werden. Ein Zähler wäre erst dann sinnvoll, wenn es hier eine Einstellung
 * dafür gäbe; bis dahin wäre eine Zahl im Code eine geratene.
 *
 * Die Beschriftung des Zählers wird trotzdem mitgegeben: Das Fundament hat
 * keinen Katalog und verlangt sie deshalb, statt ein deutsches Wort fest zu
 * verdrahten. Sichtbar wird sie erst, wenn die Anzeigedauer über 0 geht.
 */
const { notify } = useNotifier(ref(0), (n) => t('errors.closesIn', { n }))

const errorSources: Record<string, typeof instrumentsError> = {
  instruments: instrumentsError,
  actions: actionsError,
  history: historyError,
  daily: dailyError,
  refresh: refreshError,
  overrides: overridesError,
}

/** Was der Benutzer selbst auslöst: Scheitert es, darf das nicht unbemerkt bleiben. */
const CHANGE_SOURCES = ['actions', 'refresh', 'overrides']

const outageRenewing = ref(false)

/**
 * Zeigt die Ausfallmeldung neu, auch wenn sie geschlossen wurde. Der Toast
 * merkt sich das Schließen, bis sein Zustand einmal nicht mehr gilt.
 */
async function renewOutage(): Promise<void> {
  outageRenewing.value = true
  await nextTick()
  outageRenewing.value = false
}

for (const [name, source] of Object.entries(errorSources)) {
  notify(
    useOwnFailure(source, health, CHANGE_SOURCES.includes(name) ? renewOutage : undefined),
    {
      // Als Funktion, nicht als Wert: Ein Wert wird beim Registrieren
      // eingefroren und bliebe nach einem Sprachwechsel ohne Neuladen deutsch
      // über einem bereits englischen Text.
      title: () => t('errors.title'),
      type: 'error',
      // Die Meldung selbst steht schon übersetzt in der Ref — die Composables
      // legen sie beim Fehlschlag ab.
      content: () => source.value ?? '',
    },
  )
}

const rechecking = ref(false)

/** „Erneut prüfen“ — die Leiste oben zeigt, dass der Klick etwas tut. */
async function recheck(): Promise<void> {
  rechecking.value = true
  await health.checkNow()
  rechecking.value = false
}

notify(
  computed(() => health.state.value === 'offline' && !outageRenewing.value),
  {
    title: () => t('outage.title'),
    type: 'error',
    content: () => t('outage.text'),
    action: { label: () => t('outage.recheck'), onClick: () => void recheck() },
  },
)

// Aktualisieren und Aufnehmen können in Millisekunden fertig sein; ohne
// Mindestdauer blitzte die Leiste nur auf.
const progressVisible = useMinimumDuration(computed(() => refreshing.value || busy.value || rechecking.value))

// Einheitliche Chart-Serie {x = Zeit (ms), y = Kurs} aus Intraday-Ticks oder EOD.
const chartSeries = computed<{ x: number; y: number }[]>(() => {
  if (selectedRange.value === 'intraday') {
    return [...points.value]
      .reverse()
      .map((point) => ({ x: Date.parse(point.quote_time), y: point.price }))
  }
  return daily.value.map((point) => ({ x: Date.parse(point.date), y: point.close }))
})

/** Alles, was das Dashboard beim Öffnen braucht. */
async function loadOverview(): Promise<void> {
  await Promise.all([loadEnv(), loadInstruments(), loadExchanges(), loadSources()])
}

onMounted(loadOverview)

health.onRecovered(() => {
  void loadOverview()
  void loadChart()
})

async function loadChart(): Promise<void> {
  const item = selectedItem.value
  if (!item) return
  const range = selectedRange.value
  if (range === 'intraday') {
    await loadHistory(refOf(item))
  } else {
    await loadDaily(refOf(item), range)
  }
}

async function select(item: InstrumentSummary): Promise<void> {
  selectedItem.value = item
  await loadChart()
}

async function onRangeChange(range: RangeKey): Promise<void> {
  selectedRange.value = range
  await loadChart()
}

async function onRefreshAll(): Promise<void> {
  await trigger()
  await loadInstruments()
}

/** Lädt den Bestand nach einer Aufnahme und klappt die Gruppe des neuen Papiers auf. */
async function showAdded(): Promise<void> {
  const known = new Set(instruments.value.map((item) => item.symbol))
  await loadInstruments()
  for (const item of instruments.value) {
    if (!known.has(item.symbol)) expandGroup(item.type || null)
  }
}

async function onAdd(identifier: string): Promise<void> {
  if (await add(identifier)) await showAdded()
}

/** Lädt den Bestand erst nach bestätigter Speicherung neu. */
async function onConfirmAdd(): Promise<void> {
  if (await confirmAdd()) await showAdded()
}

/**
 * Trägt eine von Hand gepflegte Kennzahl ein und lädt die Liste neu.
 *
 * Das Neuladen ist nicht optional: Ob der eingetragene Wert tatsächlich
 * angezeigt wird, entscheidet die Vorrang-Regel im Backend — und die Antwort
 * darauf steht in der Liste, nicht in der Eingabe.
 */
async function onOverride(payload: {
  item: InstrumentSummary
  patch: OverridePatch
}): Promise<void> {
  await saveOverrides(payload.item, payload.patch)
  await loadInstruments()
}

async function onSetIsin(payload: { symbol: string; isin: string }): Promise<void> {
  await setIsin(payload.symbol, payload.isin)
  await loadInstruments()
}

async function onRefreshOne(item: InstrumentSummary): Promise<void> {
  refreshingSymbol.value = item.symbol
  try {
    await refreshOne(refOf(item))
    await loadInstruments()
    if (selectedItem.value?.symbol === item.symbol) await loadChart()
  } finally {
    refreshingSymbol.value = null
  }
}

// Löschen ist unwiderruflich (Kurshistorie geht mit verloren) — daher erst Rückfrage
// im UxConfirmDialog, bevor tatsächlich gelöscht wird (T-11i).
function onRemove(item: InstrumentSummary): void {
  pendingRemoval.value = item
}

async function confirmRemoval(): Promise<void> {
  const item = pendingRemoval.value
  if (!item) return
  pendingRemoval.value = null
  await remove(refOf(item))
  if (selectedItem.value?.symbol === item.symbol) closeChart()
  await loadInstruments()
}

/** Schließt das Chart-Dock und verwirft die geladene Historie. */
function closeChart(): void {
  selectedItem.value = null
  clearHistory()
  clearDaily()
}
</script>

<template>
  <!--
    Der Rahmen kommt aus dem Fundament. `position: sticky` allein hält die
    Statuszeile **nicht** unten: Sticky greift nur, solange der umschließende
    Block sichtbar ist — auf einer kurzen Seite (etwa den Einstellungen) endet
    die Leiste dort, wo der Inhalt endet, mitten im Bild. Die Shell macht die
    Spalte mindestens fensterhoch und lässt den Inhalt wachsen.
  -->
  <UxAppShell>
    <template #topbar>
      <AppHeader
        :active="activeTab"
        :refreshing="refreshing"
        @navigate="activeTab = $event"
        @refresh="onRefreshAll"
      />
    </template>

    <UxTopProgress :active="progressVisible" :label="t('common.loading')" />

    <main class="content" :class="{ 'with-dock': selectedItem && activeTab === 'assets' }">
      <template v-if="activeTab === 'assets'">
        <Toolbar :busy="busy" @add="onAdd" />
        <InstrumentsTable
          :instruments="instruments"
          :selected-symbol="selectedSymbol"
          :refreshing-symbol="refreshingSymbol"
          :saving-symbol="savingSymbol"
          :extraetf-etf-url="env?.extraetf_etf_url ?? ''"
          :extraetf-stock-url="env?.extraetf_stock_url ?? ''"
          :yahoo-url="env?.yahoo_url ?? ''"
          :field-options="metricFieldOptions"
          @select="select"
          @refresh="onRefreshOne"
          @remove="onRemove"
          @set-isin="onSetIsin"
          @override="onOverride"
          @json="jsonItem = $event"
        />
      </template>

      <ExchangesPanel v-else-if="activeTab === 'exchanges'" :data="exchanges"
        :loading="exchangesLoading" :error="exchangesError" @reload="loadExchanges" />
      <AnalysisPanel v-else-if="activeTab === 'analysis'" :instruments="instruments" />
      <FxPanel v-else-if="activeTab === 'fx'" :currencies="fxCurrencies" />
      <SettingsPanel v-else-if="activeTab === 'settings'" v-model:tab="settingsTab" :env="env" />
      <IndexHelpPanel v-else-if="activeTab === 'help'" />
    </main>

    <template #statusbar>
      <StatusBar
        :state="health.state.value"
        :version="health.version.value"
        :instrument-count="instruments.length"
        :quote-chain="quoteChain"
        @open-status="activeTab = 'settings'"
      />
    </template>

    <!-- Chart-Dock: erscheint bei Zeilen-Auswahl am unteren Rand, über der StatusBar -->
    <div v-if="selectedItem && activeTab === 'assets'" class="chart-dock">
      <HistoryChart
        :series="chartSeries"
        :currency="selectedCurrency"
        :symbol="selectedSymbol"
        :range="selectedRange"
        :loading="chartLoading"
        @range-change="onRangeChange"
        @close="closeChart"
      />
    </div>

    <JsonModal :item="jsonItem" @close="jsonItem = null" />

    <UxConfirmDialog
      :show="pendingIntake !== null"
      :title="t('confirmExchange.title')"
      :confirm-label="t('confirmExchange.confirm')"
      :cancel-label="t('table.cancel')"
      :busy="busy"
      @confirm="onConfirmAdd"
      @cancel="cancelAdd"
    >
      <div v-if="shownIntake" class="question">
        <I18nT keypath="confirmExchange.found" tag="p">
          <template #identifier><strong>{{ shownIntake.identifier }}</strong></template>
          <template #exchange><strong>{{ shownIntake.decision.preferred.name }}</strong></template>
        </I18nT>
        <I18nT keypath="confirmExchange.alternative" tag="p">
          <template #exchange><strong>{{ shownIntake.decision.exchange }}</strong></template>
          <template #currency><strong>{{ shownIntake.decision.currency }}</strong></template>
        </I18nT>
      </div>
    </UxConfirmDialog>

    <UxConfirmDialog
      :show="pendingRemoval !== null"
      :title="t('confirmDelete.title')"
      :confirm-label="t('table.remove')"
      :cancel-label="t('table.cancel')"
      danger
      @confirm="confirmRemoval"
      @cancel="pendingRemoval = null"
    >
      <div v-if="shownRemoval" class="question">
        <p class="question__item">
          <strong>{{ shownRemoval.name }}</strong>
          <span class="question__detail mono">{{ shownRemoval.symbol }}</span>
        </p>
        <p class="question__detail">{{ t('confirmDelete.history', shownRemoval.history_count) }}</p>
        <p class="question__detail">{{ t('confirmDelete.irreversible') }}</p>
      </div>
    </UxConfirmDialog>
  </UxAppShell>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.content {
  /*
   * **1200 px sind eine Lesebreite, keine Tabellenbreite.**
   *
   * Die Grenze gilt für alles, was man liest: Eine Zeile Fließtext über die
   * volle Breite eines großen Schirms ist unlesbar. Die Assets-Tabelle darf
   * sie überschreiten, weil sie nichts erzählt, sondern Spalten zeigt —
   * andernfalls landet die Aktionsspalte hinter `overflow-x`, während rechts
   * Fensterbreite ungenutzt bleibt.
   */
  max-width: 1200px;
  margin: 0 auto;

  // Die Tabelle spannt bis 1600 px, ohne das Textmaß darüber anzutasten;
  // der Datenhinweis darunter folgt derselben Breite und bleibt links bündig.
  :deep(.table.card),
  :deep(.table-notice) {
    width: min(1600px, calc(100vw - 2.5rem));
    max-width: none;
    margin-inline: calc((100% - min(1600px, 100vw - 2.5rem)) / 2);
  }
  /*
   * Kein Ausgleich mehr für die Leisten: Sie standen früher per `position:
   * fixed` über dem Inhalt, jetzt hält die Shell sie als Spalte — der Inhalt
   * beginnt und endet von selbst an der richtigen Stelle.
   */
  padding: 1.25rem;

  // Bei offenem Chart-Dock: Platz lassen, damit das Tabellenende erreichbar bleibt
  &.with-dock { padding-bottom: calc(30vh + 7rem); }
}

/* Inhalt der Rückfragen; Rahmen und Knöpfe bringt `UxConfirmDialog` mit. */
.question {
  display: grid;
  gap: var(--space-2);
  overflow-wrap: anywhere;

  p { margin: 0; }

  &__item {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: var(--space-2);
  }

  &__detail { @include muted(var(--font-sm)); }
}

.chart-dock {
  position: fixed;
  left: 0;
  right: 0;
  bottom: $status-h;
  z-index: 15;
  background: token(--surface-page, 0.94);
  backdrop-filter: blur(8px);
  border-top: 1px solid $color-border;
  padding: 0.6rem 1.25rem 0.75rem;

  // Card-Chrome des Charts im Dock neutralisieren — das Dock ist der Rahmen
  :deep(.chart) {
    border: none;
    background: transparent;
    padding: 0;
    margin: 0;
    max-width: 1200px;
    margin-inline: auto;
  }
}
</style>
