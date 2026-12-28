<script setup lang="ts">
import { I18nT, useI18n } from 'vue-i18n'

import { tabHref } from '../composables/useHashTab'
import { MSCI_INDEX_EXAMPLE } from '../config'
import { formatDateTime } from '../utils/datetime'
import { CHECKED_ON, LISTED_INDEXES } from '../utils/indexCatalog'
import CopyButton from './CopyButton.vue'
import IndexBuilder from './IndexBuilder.vue'

/**
 * Hilfe zu Indizes: zuerst alle mit langer Kursreihe, fertig zum Kopieren.
 *
 * Der Baukasten für andere MSCI-Kürzel ist eingeklappt: Kaum eine seiner
 * Kombinationen hat eine Kursreihe, und die mit einer stehen schon in der Liste.
 *
 * Zum Nachschlagen, deshalb nicht im Menü — der Weg hierher ist das
 * Fragezeichen am Eingabefeld der Assets.
 */
const { t, locale } = useI18n()
</script>

<template>
  <article class="index-help">
    <section class="card">
      <h2>{{ t('indexHelp.title') }}</h2>
      <I18nT keypath="indexHelp.intro" tag="p" class="index-help__text">
        <template #assets><a :href="tabHref('assets')">{{ t('nav.assets') }}</a></template>
      </I18nT>
      <h3>{{ t('indexHelp.listTitle') }}</h3>
      <p class="index-help__text">{{ t('indexHelp.listText') }}</p>
      <div class="index-help__groups">
        <section v-for="(entries, group) in LISTED_INDEXES" :key="group">
          <h4>{{ t(`indexHelp.groups.${group}`) }}</h4>
          <ul>
            <li v-for="entry in entries" :key="entry.symbol">
              <strong>{{ entry.name }}</strong>
              <span class="index-help__symbol">
                <code class="mono">{{ entry.symbol }}</code>
                <CopyButton :text="entry.symbol" />
              </span>
              <span class="index-help__meta">
                {{ t('indexHelp.since', { currency: entry.currency, year: entry.since.slice(0, 4) }) }}
                <template v-if="entry.withDividends"> · {{ t('indexHelp.withDividends') }}</template>
              </span>
            </li>
          </ul>
        </section>
      </div>
    </section>

    <!-- `details` statt NCollapse: ohne Zutun mit der Tastatur bedienbar und für Hilfstechnik benannt. -->
    <details class="card">
      <summary>
        <h3>{{ t('indexHelp.build') }}</h3>
        <span class="index-help__meta">{{ t('indexHelp.buildText') }}</span>
      </summary>
      <div class="index-help__more">
        <IndexBuilder />
        <section>
          <h4>{{ t('indexHelp.numbersTitle') }}</h4>
          <I18nT keypath="indexHelp.numbersText" tag="p" class="index-help__text">
            <template #link>
              <a :href="MSCI_INDEX_EXAMPLE.url" target="_blank" rel="noopener noreferrer">{{ MSCI_INDEX_EXAMPLE.name }}</a>
            </template>
            <template #number><strong class="mono">{{ MSCI_INDEX_EXAMPLE.code }}</strong></template>
          </I18nT>
        </section>
      </div>
    </details>

    <p class="index-help__meta">{{ t('indexHelp.checked', { date: formatDateTime(CHECKED_ON, locale) }) }}</p>
  </article>
</template>

<style scoped lang="scss">
.index-help {
  @include stack(var(--space-4));
  overflow-wrap: anywhere;

  // `base.scss` setzt `h2` auf Kartentitel-Größe; hier ist es der Seitentitel.
  h2 { font-size: var(--font-xl); }
  h3 { margin: 0 0 var(--space-3); }
  h4 { @include gruppen-label; margin-top: 0; }

  &__text {
    max-width: 72ch;
    margin: 0 0 var(--space-4);

    &:last-child { margin-bottom: 0; }
  }
  &__meta { @include muted(var(--font-sm)); margin: 0; }

  &__groups {
    display: grid;
    gap: var(--space-6);

    @include up(md) { grid-template-columns: repeat(2, 1fr); }
    @include up(lg) { grid-template-columns: repeat(4, 1fr); }
  }

  summary {
    cursor: pointer;

    // Einzeilig neben dem Dreieck; der Satz dazu steht darunter.
    h3 { display: inline; }
    .index-help__meta { display: block; margin-top: var(--space-1); }
  }
  &__more { @include stack(var(--space-6)); margin-top: var(--space-4); }

  ul { @include stack(var(--space-3)); list-style: none; margin: 0; padding: 0; }
  li { @include stack(0); }

  // Links bündig: Die Bestätigung erscheint rechts daneben und verschiebt nichts.
  &__symbol { @include row(var(--space-1)); }
}
</style>
