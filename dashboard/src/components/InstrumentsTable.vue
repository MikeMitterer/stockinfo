<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton, NSelect } from 'naive-ui'

import { UxCaret, useIsCompact } from '@mmit/ux-foundation'
import { SORT_KEYS, useTableSort, type SortKey } from '../composables/useTableSort'
import { useCollapsedGroups } from '../composables/useCollapsedGroups'
import GroupActions from './GroupActions.vue'
import InfoHint from './InfoHint.vue'
import InstrumentActions from './InstrumentActions.vue'
import InstrumentCard from './InstrumentCard.vue'
import InstrumentDrilldown from './InstrumentDrilldown.vue'
import InstrumentGroupHeader from './InstrumentGroupHeader.vue'
import IsinEditor from './IsinEditor.vue'
import MetricValue from './MetricValue.vue'
import { acceptsIsin, isinOf, symbolOf } from '../types'
import type { OverridePatch, InstrumentSummary, OverrideField } from '../types'
import { groupInstruments } from '../utils/instrumentGroups'
import { instrumentTypeLabel } from '../utils/instrumentTypes'
import { formatTwoDecimals } from '../utils/numberFormat'

const props = defineProps<{
  instruments: InstrumentSummary[]
  refreshingSymbol: string | null
  /** Papier, dessen manuelle Kennzahlen gerade gespeichert werden. */
  savingSymbol: string | null
  extraetfEtfUrl: string
  extraetfStockUrl: string
  yahooUrl: string
  /** Vorschläge je Textfeld für den Detailbereich — einmal weiter oben gebildet. */
  fieldOptions?: Partial<Record<OverrideField, string[]>>
}>()

const emit = defineEmits<{
  (event: 'refresh', item: InstrumentSummary): void
  (event: 'remove', item: InstrumentSummary): void
  (event: 'set-isin', payload: { symbol: string; isin: string }): void
  (event: 'json', item: InstrumentSummary): void
  (
    event: 'override',
    payload: { item: InstrumentSummary; patch: OverridePatch },
  ): void
}>()

const { t, locale } = useI18n()

const compact = useIsCompact()

const { sortKey, direction, toggle, setSortKey, setDirection, sort, init: initSort } = useTableSort()
initSort()

// Sortierbare Spaltenköpfe: Label-Key aus dem Katalog + optionale Zellklasse.
// Spalten und Reihenfolge kommen aus `SORT_KEYS`; der `Record` lässt keine aus.
const COLUMN_LAYOUT: Record<SortKey, { label: string; align?: string }> = {
  symbol: { label: 'table.colSymbol' },
  isin: { label: 'table.colIsin' },
  name: { label: 'table.colName' },
  type: { label: 'table.colType' },
  latest_price: { label: 'table.colPrice', align: 'num' },
  ter: { label: 'table.colTer', align: 'num' },
  volatility: { label: 'table.colVola', align: 'num' },
  accumulating: { label: 'table.colAccumulating', align: 'center' },
}
const columns = SORT_KEYS.map((key) => ({ key, ...COLUMN_LAYOUT[key] }))

const { isCollapsed, collapseAll, expandAll, toggle: toggleGroup } = useCollapsedGroups()

const groups = computed(() => groupInstruments(
  sort(props.instruments),
  sortKey.value === 'type' ? direction.value : null,
))

/** ID des Bereichs einer Gruppe, auf den ihr Kopf verweist. */
function groupId(type: string | null): string {
  return `assets-group-${type ?? 'untyped'}`
}

/**
 * Auswahlliste der mobilen Sortierzeile.
 *
 * Der erste Eintrag ist der Leerlauf: Ohne ihn ließe sich eine einmal gesetzte
 * Sortierung nicht mehr abschalten. Er trägt den leeren Wert, damit die
 * Auswahl ihn als „nichts gewählt" zeigt.
 */
const sortOptions = computed(() => [
  { value: '', label: t('table.sortNone') },
  ...columns.map((column) => ({ value: column.key, label: t(column.label) })),
])

/**
 * Kehrt die Sortierrichtung in der Kartenansicht um (nur auf/ab). `toggle()`
 * kann das nicht liefern — bei gleichbleibendem Schlüssel schaltet es beim
 * zweiten Aufruf die Sortierung ganz aus, was ein eigener Richtungsknopf
 * nicht soll. `setDirection()` persistiert dabei wie ein Header-Klick.
 */
function toggleSortDirection(): void {
  setDirection(direction.value === 'asc' ? 'desc' : 'asc')
}

/** Übernimmt die Auswahl der mobilen Sortierleiste (leer = aus). */
function onSortSelect(value: string): void {
  setSortKey(value === '' ? null : (value as SortKey))
}

/*
 * Die offenen Detailbereiche, gehalten über das Symbol des Papiers — nicht über
 * einen Index, der bei jeder Umsortierung ein anderes Papier träfe. Mehrere
 * zugleich, damit sich zwei Kursverläufe vergleichen lassen.
 */
const openSymbols = ref(new Set<string>())

/** Ist der Detailbereich dieses Papiers gerade offen? */
function isOpen(item: InstrumentSummary): boolean {
  return openSymbols.value.has(item.symbol)
}

/**
 * Öffnet/schließt den Detailbereich eines Papiers, von jeder Stelle seiner Zeile.
 *
 * Eigener Name statt `toggle`: Das ist schon die Spaltensortierung von
 * `useTableSort()`, ein zweiter `toggle` für etwas ganz anderes wäre hier
 * verwirrend.
 */
function toggleDrawer(item: InstrumentSummary): void {
  if (!openSymbols.value.delete(item.symbol)) openSymbols.value.add(item.symbol)
}

/**
 * Naive UI meldet eine offene Auswahlliste über diese Klasse am Feld.
 *
 * Sie ist im Browser gemessen, nicht aus der Dokumentation abgeschrieben:
 * geschlossen trägt das Feld `n-base-selection`, offen zusätzlich
 * `n-base-selection--active`. Dass hier ein fremder Klassenname steht, ist der
 * Preis dafür, dass Naive den Zustand sonst nirgends nach außen gibt — weder
 * über `aria-expanded` noch über ein Event. Benennt Naive sie um, fällt der
 * zugehörige Test, nicht die Oberfläche: Der Detailbereich schlösse dann wieder
 * eine Taste zu früh.
 */
const NAIVE_SELECT_OPEN = 'n-base-selection--active'

/**
 * War beim letzten Escape eine Auswahlliste offen?
 *
 * Der Umweg über ein Merkfeld ist **erzwungen**, und zwar durch eine Messung:
 * Naive schließt die Liste in der Ziel-Phase, also nach dem Capture und vor
 * jedem Handler weiter oben. Am Wurzelelement angekommen ist die Klasse
 * bereits weg — dort lässt sich nicht mehr feststellen, dass gerade eine Liste
 * zuging.
 *
 * | Phase                     | Liste offen |
 * |---------------------------|-------------|
 * | `document`, Capture       | ja          |
 * | `section`, Capture        | ja          |
 * | `section`, Bubble         | **nein**    |
 *
 * Also wird im Capture gemerkt und im Bubble entschieden. Beides in den
 * Capture zu ziehen geht nicht: `defaultPrevented` von `UxInlineNumber` steht
 * dort noch nicht, das Feld setzt es erst am Ziel.
 */
let selectWasOpen = false

/** Hält im Capture fest, was im Bubble nicht mehr zu sehen ist. */
function onEscapeCapture(event: KeyboardEvent): void {
  selectWasOpen =
    event.target instanceof Element && event.target.closest(`.${NAIVE_SELECT_OPEN}`) !== null
}

/**
 * Escape schließt den Detailbereich, aus dem oder aus dessen Zeile die Taste
 * kommt; von anderswo in der Tabelle schließt sie alle.
 *
 * Der Handler sitzt am Wurzelelement der Komponente, nicht am `document`:
 * Öffnen und Schließen betreffen nur diese Tabelle, und ein globaler Listener
 * müsste eigens wieder abgeräumt werden. Aus dem Knopf wie aus dem Detailbereich
 * steigt die Taste ohnehin hierher hoch.
 *
 * Zwei Dinge halten den Detailbereich offen, und sie prüfen dasselbe auf zwei
 * Wegen, weil die Bedienelemente sich unterschiedlich verhalten:
 *
 * 1. `defaultPrevented` — so meldet sich `UxInlineNumber`, das mit Escape
 *    seinen Entwurf verwirft.
 * 2. Eine **offene** Auswahlliste darüber, festgehalten in `selectWasOpen`.
 *    Die vier Textfelder des Detailbereichs (Anbieter, Replikationsart,
 *    Fondsdomizil, Fondswährung) sind `NSelect`, und Naive ruft bei Escape
 *    kein `preventDefault()` — die Taste stieg unverbraucht hierher hoch und
 *    nahm Liste und Detailbereich auf einmal weg.
 *
 * Gemerkt wird ausdrücklich **offen**, nicht „kam aus einem Auswahlfeld": Bei
 * geschlossener Liste gehört die Taste wieder dem Detailbereich, sonst käme man
 * mit dem Fokus im Feld per Tastatur nicht mehr heraus.
 */
function onEscape(event: KeyboardEvent): void {
  const wasOpen = selectWasOpen
  selectWasOpen = false

  if (event.defaultPrevented) return
  if (wasOpen) return
  const row = event.target instanceof Element ? event.target.closest<HTMLElement>('tr[data-symbol]') : null
  if (row?.dataset.symbol) openSymbols.value.delete(row.dataset.symbol)
  else openSymbols.value.clear()
}

/** Baut den extraETF-Profil-Link (ISIN-basiert, ETF/Stock unterschieden). */
function extraetfLink(item: InstrumentSummary): string {
  const isin = isinOf(item.identity)
  if (!isin) return ''
  const template = item.type === 'etf' ? props.extraetfEtfUrl : props.extraetfStockUrl
  return template ? template.replace('{isin}', isin) : ''
}

/** Baut den Yahoo-Finance-Link (Symbol-basiert). */
function yahooLink(item: InstrumentSummary): string {
  return props.yahooUrl ? props.yahooUrl.replace('{symbol}', item.symbol) : ''
}

/** Formatiert einen Kurs mit zwei Nachkommastellen (oder Platzhalter), sprachabhängig. */
function price(value: number | null): string {
  return value === null
    ? t('common.noValue')
    : formatTwoDecimals(value, locale.value)
}


</script>

<template>
  <section class="table card" @keydown.esc.capture="onEscapeCapture" @keydown.esc="onEscape">
    <div class="table__head" :class="{ 'table__head--compact': compact }">
      <div class="table__title">
        <h2>{{ t('table.title') }}</h2>
        <GroupActions
          v-if="instruments.length > 0"
          @collapse="collapseAll(groups.map((group) => group.type))"
          @expand="expandAll"
        />
      </div>
      <div v-if="compact && instruments.length > 0" class="tsort">
        <!--
          Naives Auswahlliste statt eines nativen `select`: Sie bringt Tastatur
          und Beschriftung selbst mit, und die Oberfläche bleibt in einer
          Formensprache. Die frühere Lösung legte ein transparentes `select`
          über einen eigenen Trigger — zwei Elemente für eine Aufgabe.
        -->
        <NSelect
          class="tsort__select"
          size="small"
          :value="sortKey ?? ''"
          :options="sortOptions"
          :aria-label="t('table.sortBy')"
          @update:value="onSortSelect"
        />
        <NButton
          v-if="sortKey !== null"
          class="tsort__dir"
          size="small"
          :title="direction === 'asc' ? t('table.sortAsc') : t('table.sortDesc')"
          @click="toggleSortDirection"
        >
          {{ direction === 'asc' ? '▲' : '▼' }}
        </NButton>
      </div>
    </div>
    <p v-if="instruments.length === 0" class="empty">
      {{ t('table.empty') }}
    </p>
    <template v-else-if="compact">
      <section v-for="group in groups" :key="groupId(group.type)" class="card-group">
        <h3 class="card-group__head">
          <InstrumentGroupHeader
            :type="group.type"
            :count="group.items.length"
            :collapsed="isCollapsed(group.type)"
            :controls="groupId(group.type)"
            @toggle="toggleGroup(group.type)"
          />
        </h3>
        <div v-show="!isCollapsed(group.type)" :id="groupId(group.type)" class="cards">
          <InstrumentCard
            v-for="item in group.items"
            :key="item.symbol"
            :item="item"
            :refreshing="item.symbol === refreshingSymbol"
            :saving="item.symbol === savingSymbol"
            :extraetf-url="extraetfLink(item)"
            :yahoo-url="yahooLink(item)"
            :field-options="fieldOptions"
            @refresh="emit('refresh', $event)"
            @remove="emit('remove', $event)"
            @json="emit('json', $event)"
            @set-isin="emit('set-isin', $event)"
            @override="emit('override', { item, patch: $event })"
          />
        </div>
      </section>
    </template>
    <div v-else class="scroll">
      <table class="data-table">
        <thead>
          <tr>
            <!-- Der Umschalter hat eine eigene Spalte; er ist keine Kennung. -->
            <th class="caret-col"></th>
            <th
              v-for="column in columns"
              :key="column.key"
              class="sortable"
              :class="column.align"
              :aria-sort="
                sortKey === column.key
                  ? direction === 'asc' ? 'ascending' : 'descending'
                  : undefined
              "
              @click="toggle(column.key)"
            >
              {{ t(column.label) }}
              <!--
                `@click.stop`: Der Spaltenkopf sortiert bei jedem Klick — ohne
                das würde schon das Antippen des Fragezeichens die Tabelle
                umsortieren.
              -->
              <!--
                Der Hinweis steht **einmal je Spalte**, nicht in jeder Zelle.
                Ein Tooltip an jedem Strich erklärt beim ersten Mal etwas und
                stört danach jedes Mal.
              -->
              <span v-if="column.key === 'symbol'" class="th-hint" @click.stop>
                <InfoHint :text="t('table.noSymbolReason')" />
              </span>
              <span v-if="column.key === 'isin'" class="th-hint" @click.stop>
                <InfoHint :text="t('table.noIsinReason')" />
              </span>
              <span v-if="sortKey === column.key" class="arrow">
                {{ direction === 'asc' ? '▲' : '▼' }}
              </span>
            </th>
            <th></th>
          </tr>
        </thead>
        <!--
          Kopf und Zeilen je Gruppe in eigenem `tbody` derselben Tabelle: Die
          Spalten bleiben über alle Gruppen ausgerichtet. Das `template` rückt
          seinen Inhalt bewusst nicht ein, sonst stünde die Zeile eine Stufe
          tiefer als nötig.
        -->
        <template v-for="group in groups" :key="groupId(group.type)">
        <tbody>
          <tr class="group-row">
            <th :colspan="columns.length + 2" scope="colgroup">
              <InstrumentGroupHeader
                :type="group.type"
                :count="group.items.length"
                :collapsed="isCollapsed(group.type)"
                :controls="groupId(group.type)"
                @toggle="toggleGroup(group.type)"
              />
            </th>
          </tr>
        </tbody>
        <tbody v-show="!isCollapsed(group.type)" :id="groupId(group.type)">
          <template v-for="item in group.items" :key="item.symbol">
            <tr
              class="instrument-row"
              :class="{ open: isOpen(item) }"
              :data-symbol="item.symbol"
              @click="toggleDrawer(item)"
            >
              <td class="caret-col">
                <button
                  type="button"
                  class="row-toggle caret-only"
                  :aria-expanded="isOpen(item)"
                  :aria-controls="`details-${item.symbol}`"
                  :aria-label="t('table.toggleDetails')"
                  @click.stop="toggleDrawer(item)"
                >
                  <UxCaret :open="isOpen(item)" />
                </button>
              </td>
              <td class="sym mono">
                <!--
                  Ein Papier der Form `isin_only` hat kein Börsensymbol. Der
                  Strich steht an dessen Stelle und **in derselben
                  Schaltfläche** — ein Klick öffnet damit den Detailbereich,
                  so wie es das Symbol täte. Eine andere Wirkung an derselben
                  Stelle wäre eine unsichtbare Ausnahme.
                -->
                <button
                  type="button"
                  class="row-toggle"
                  :aria-expanded="isOpen(item)"
                  :aria-controls="`details-${item.symbol}`"
                  :aria-label="symbolOf(item) ? undefined : t('table.noSymbolReason')"
                  @click.stop="toggleDrawer(item)"
                >
                  <!--
                    Ein Papier der Form `isin_only` hat kein Börsensymbol; der
                    Strich steht an seiner Stelle und in derselben
                    Schaltfläche, tut also dasselbe. Warum er dort steht,
                    erklärt der Hinweis am Spaltenkopf.
                  -->
                  {{ symbolOf(item) ?? t('common.noValue') }}
                </button>
              </td>
              <td class="mono dim isin-cell">
                <span v-if="isinOf(item.identity)">{{ isinOf(item.identity) }}</span>
                <IsinEditor
                  v-else-if="acceptsIsin(item.identity)"
                  :symbol="item.symbol"
                  @save="emit('set-isin', $event)"
                />
                <!--
                  Kein Wert heißt hier dasselbe wie in jeder anderen Spalte:
                  ein Strich. Ein sichtbarer Erklärtext bestimmte sonst die
                  Spaltenbreite für **alle** Zeilen — eine ISIN braucht zwölf
                  Zeichen, ein Satz das Doppelte.
                -->
                <span v-else class="dim">{{ t('common.noValue') }}</span>
              </td>
              <td class="name">
                <button
                  type="button"
                  class="row-toggle"
                  :aria-expanded="isOpen(item)"
                  :aria-controls="`details-${item.symbol}`"
                  @click.stop="toggleDrawer(item)"
                >
                  {{ item.name }}
                </button>
              </td>
              <td>
                <span v-if="item.type" class="badge type" :class="item.type">{{ instrumentTypeLabel(item.type) }}</span>
                <span v-else class="dim">{{ t('common.noValue') }}</span>
              </td>
              <td class="num mono">
                {{ price(item.latest_price) }}
                <span class="ccy">{{ item.latest_currency ?? '' }}</span>
              </td>
              <!--
                Die drei Kennzahlen sind hier nur noch zu sehen (T-09) — gepflegt
                wird in der aufklappbaren Zeile, nicht mehr an Ort und
                Stelle in der Zelle.
              -->
              <td class="num mono dim"><MetricValue :item="item" field="ter" /></td>
              <td class="num mono dim"><MetricValue :item="item" field="volatility" /></td>
              <td class="center"><MetricValue :item="item" field="accumulating" /></td>
              <td class="actions" @click.stop>
                <InstrumentActions
                  :extraetf-url="extraetfLink(item)"
                  :yahoo-url="yahooLink(item)"
                  :refreshing="item.symbol === refreshingSymbol"
                  @json="emit('json', item)"
                  @refresh="emit('refresh', item)"
                  @remove="emit('remove', item)"
                />
              </td>
            </tr>
            <tr v-if="isOpen(item)" :id="`details-${item.symbol}`" class="details-row" :data-symbol="item.symbol">
              <td :colspan="columns.length + 2">
                <InstrumentDrilldown
                  class="details-row__panel"
                  :item="item"
                  :busy="item.symbol === savingSymbol"
                  :field-options="fieldOptions"
                  @commit="emit('override', { item, patch: $event })"
                />
              </td>
            </tr>
          </template>
        </tbody>
        </template>
      </table>
    </div>
  </section>
  <!-- Einmal für die ganze Übersicht, unter der Karte; Breite folgt ihr (AppDashboard). -->
  <p v-if="instruments.length > 0" class="table-notice">{{ t('table.dataNotice') }}</p>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.table {
  // globale .card-Basis mit kompakterem Padding; der Hinweis folgt direkt darunter
  padding: 1rem 1.1rem;
  margin: 0;
}

// Überschrift und die zwei Symbole für alle Gruppen. Den Abstand nach unten
// trägt die Kopfzeile, sonst säßen die Symbole nicht mittig neben der h2.
.table__title {
  @include row(var(--space-2));

  h2 { margin: 0; }
}
.table__head { margin-bottom: 0.5rem; }

// Erst in der Kartenansicht (T-11c-Feedback) steht rechts daneben die
// Sortierzeile.
.table__head--compact {
  display: flex;
  // Icon + Text der Sortierzeile liegen selbst in einem inline-flex und haben
  // keine sauber gemeinsame Baseline mit der h2 — vertikal zentriert liest
  // sich verlässlicher als eine zusammengehörige Zeile.
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
}

.empty { color: $color-muted; margin: 0.25rem 0 0; }
// Container, damit der Detailbereich die sichtbare Breite kennt (`100cqi`).
.scroll { overflow-x: auto; container-type: inline-size; }

.cards { display: flex; flex-direction: column; }

.card-group__head { margin: 0 0 var(--space-2); }

// Der Gruppenkopf ist eine Gliederung, keine Datenzeile: Fläche und Abstand
// bringt er selbst mit.
.group-row > th { padding: 0; }

// Schriftbild wie StockPortfolios Hinweis unter Dashboard- und Rebalancing-Tabelle.
.table-notice {
  margin: var(--space-1) 0 0;
  color: $color-muted;
  font-size: var(--font-xs);
  line-height: 1.45;
}

// `.visually-hidden` stand hier als scoped Kopie — die Annahme „im Projekt
// bislang keine geteilte Fassung vorhanden" stimmte schon damals nicht:
// `@mmit/ux-foundation/styles/reset.css` bringt die Klasse global mit (via
// `main.ts` geladen). Das Sortier-`<label>`, für das sie gedacht war, gibt es
// seit dem Umbau auf `NSelect` ohnehin nicht mehr.

// Leise, rechtsbündige Zeile statt Formularleiste (T-11c). Die Auswahl selbst
// bringt ihre Gestaltung von Naive UI mit — hier steht nur, wo sie sitzt und
// wie breit sie sein darf.
.tsort {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  // Gibt neben Überschrift und Symbolen nach, statt aus der Zeile zu ragen.
  flex: 0 1 auto;
  min-width: 0;
}

.tsort__select {
  // Ohne Ausgangsbreite schrumpft die Auswahl im Flex-Container auf ihren
  // Mindestinhalt — von "Marktwert" bliebe ein "M".
  flex: 0 1 11rem;
  width: 11rem;
}

// Nichts als die Ausrichtung: Größe, Fläche und Rundung bringt der Knopf
// selbst mit. Hier standen vorher Farbe, Hintergrund, Radius und ein
// negatives Margin — damit war er eine zweite Sorte Knopf und stand
// sichtbar höher als die Auswahl daneben.
.tsort__dir {
  flex: none;
}

thead th { font-weight: 600; }
thead th.sortable {
  cursor: pointer;
  user-select: none;
  white-space: nowrap;
  &:hover { color: $color-accent; }
  /*
   * Der Zeiger braucht denselben Abstand wie der Hinweis. Ohne ihn stößt er
   * direkt an das Fragezeichen — gemessen null Pixel Lücke —, und die beiden
   * verschmelzen zu einem unleserlichen Zeichen.
   */
  .arrow { color: $color-accent; font-size: 0.6rem; margin-left: 0.25rem; }
  // Der Hinweis sortiert nicht — also auch kein Sortier-Zeiger darüber.
  .th-hint { cursor: default; margin-left: 0.25rem; }
}
/*
 * Etwas enger als sonst, und das ist gemessen: Mit `nowrap` in den
 * Zahlenspalten und dem Fragezeichen an „Pkt." brauchte die Tabelle 1150 px bei
 * 1123 verfügbaren — die letzten 27 px klemmten ausgerechnet den Löschen-Knopf
 * ab. Zehn Spalten mal 0.3 rem holen das zurück, ohne dass die Zeile gedrängt
 * aussieht.
 */
tbody td { padding: 0.5rem 0.55rem; border-bottom: 1px solid token(--border-default, 0.5); }
thead th { padding-inline: 0.55rem; }
.instrument-row {
  cursor: pointer;
  transition: background 0.1s ease;
  &:hover { background: $color-surface-2; }
  &.open { background: token(--accent, 0.12); box-shadow: inset 3px 0 0 $color-accent; }
}

/*
 * Zahlenspalten brechen nicht um. Ohne das drückt jede Spalte, die etwas
 * breiter wird — das Fragezeichen an „Pkt." reicht schon —, den Kurs auf zwei
 * Zeilen: die Zahl oben, die Währung darunter. Passt die Tabelle dann nicht
 * mehr, rollt sie waagrecht (`.scroll`), statt die Zahlen zu zerlegen.
 */
.num { text-align: right; white-space: nowrap; }
.center { text-align: center; }
.dim { color: $color-muted; }

.badge.thes {
  color: $color-muted;
  background: $color-surface-2;
  &.acc { color: $color-accent; background: token(--accent, 0.15); }
}
.sym { font-weight: 600; }
.name { max-width: 260px; }
.ccy { color: $color-muted; font-size: 0.75rem; margin-left: 0.2rem; }

.isin-cell { white-space: nowrap; }

/*
 * Kennung öffnet die Zeile (ux-standards): ein zurückgesetzter Knopf, der wie
 * der bisherige Text aussieht — Markierung erst beim Überfahren/Fokus, eine
 * gepunktete Linie statt einer dauerhaften Unterstreichung. Bei zwanzig Zeilen
 * wäre jede Kennung sonst ein durchgehend blauer Verweis.
 */
.row-toggle {
  display: inline;
  max-width: 100%;
  /*
   * **Caret und Ticker sind ein Wort.** Ohne das bricht die Zeile genau
   * zwischen beiden um, sobald die Spalte schmal wird: Das Dreieck steht dann
   * allein über `EUNL.DE` und sieht aus wie ein Aufzählungszeichen, nicht wie
   * ein Aufklapper.
   *
   * Dieselbe Entscheidung wie bei den Zahlenspalten weiter oben: Was
   * zusammengehört, wird nicht zerlegt — passt die Tabelle nicht mehr, rollt
   * sie waagrecht.
   */
  white-space: nowrap;
  border: none;
  background: none;
  padding: 0;
  margin: 0;
  font: inherit;
  color: inherit;
  text-align: left;
  cursor: pointer;

  &:hover, &:focus-visible {
    text-decoration: underline dotted;
    text-underline-offset: 0.2em;
  }
}

/*
 * Aussehen und Drehung des Pfeils stehen in `UxCaret` (Fundament) — hier nur,
 * was die Umgebung angeht: Abstand zur Kennung und die Akzentfarbe. Das Symbol
 * zeichnet in `currentColor`, damit jede Umgebung selbst entscheidet.
 *
 * `display: inline-block` am Pfeil hält die gepunktete Linie des Knopfes von
 * ihm fern: Ein atomarer Kasten erbt die Unterstreichung des Textes nicht.
 */
.row-toggle .ux-caret {
  margin-right: 0.3rem;
  color: $color-accent;
}

/*
 * Der Umschalter steht in einer eigenen, schmalen Spalte.
 *
 * `min-width` und nicht nur `width`: In einer Tabelle ist `width` ein Wunsch.
 * Wird die Tabelle enger als ihr Inhalt, verteilt der Layout-Algorithmus die
 * Knappheit über alle Spalten — auch über die schmalste. Das Zeichen wird
 * dabei **horizontal** gestaucht und steht verzerrt da, weil seine Höhe
 * bleibt.
 */
.caret-col {
  width: 1.75rem;
  min-width: 1.75rem;
  padding-right: 0;
  text-align: center;
}

.row-toggle.caret-only {
  padding: 0;
  color: inherit;

  // Das Zeichen behält seine Kantenlänge, egal wie eng die Spalte wird.
  :deep(svg) {
    flex: none;
    width: 0.9375rem;
    min-width: 0.9375rem;
  }
}

// In der Namensspalte übernimmt der Knopf die Kürzung, die vorher an der
// Zelle selbst hing — die Zelle bleibt nur noch der Breitenrahmen dafür.
.name .row-toggle {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

// Kursverlauf und Zusatzinfos: eigene Zeile unter der Instrumentenzeile, über
// die volle Spaltenbreite. Ein Klick auf die Fläche selbst löst nichts aus.
.details-row {
  td {
    // Seitlich der Platz, um den die Reiterleiste für ihren Tastaturring
    // übersteht (6 px, `UxSettingsTabs`); ohne ihn rollt die Tabelle.
    padding: 0 var(--space-3);
    border-bottom: 1px solid token(--border-default, 0.5);
  }
}

// So breit wie das Sichtbare, nicht wie die Tabelle: Unter rund 1150 px ist sie
// breiter als ihr Rahmen, und Zeitraumwahl und jüngste Kurse lägen außerhalb.
// Beim seitlichen Rollen bleibt der Bereich stehen.
.details-row__panel {
  position: sticky;
  left: var(--space-3);
  width: calc(100cqi - 2 * var(--space-3));
}

// Varianten der globalen .badge-Pill
.badge.type { @include instrument-type-badge; }

/*
 * **Die Zelle bleibt eine Tabellenzelle.** Hier stand `display: flex`, und das
 * ist bei einem `<td>` teurer, als es aussieht: Die Zelle verlässt damit das
 * Tabellenlayout. Sie zählt nicht mehr zur berechneten Tabellenbreite, und ihr
 * `border-bottom` wird um eine eigene Box gezeichnet statt über die Zeile —
 * sichtbar als Trennstrich, der vor den Aktionsknöpfen **abbricht**, während
 * die Knöpfe daneben ins Leere ragen. Bei breitem Fenster fiel es nicht auf,
 * weil die Zelle zufällig passte.
 *
 * Rechtsbündig und ohne Umbruch erreicht dasselbe, ohne das Layout zu
 * verlassen; den Abstand macht der Zwischenraum der Geschwister.
 */
.actions {
  text-align: right;
  white-space: nowrap;

  > * {
    vertical-align: middle;
  }

  > * + * {
    margin-inline-start: 0.3rem;
  }
}

@keyframes spin { to { transform: rotate(360deg); } }
</style>
