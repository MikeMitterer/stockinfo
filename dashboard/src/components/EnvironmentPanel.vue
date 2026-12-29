<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NAlert } from 'naive-ui'

import InfoHint from './InfoHint.vue'
import { REPOSITORY_URL } from '../config'
import type { EnvInfo } from '../types'

defineProps<{ env: EnvInfo | null; error?: string | null }>()

const { t } = useI18n()

// .env.example im Projekt-Repo (Verweis auf die Schlüssel-Vorlage).
const ENV_EXAMPLE_URL = `${REPOSITORY_URL}/blob/master/.env.example`
</script>

<template>
  <NAlert v-if="error" type="error" :bordered="false">{{ error }}</NAlert>
  <section v-if="env" class="env card">
    <h2>{{ t('env.title') }}</h2>
    <p class="hint">{{ t('env.refreshNote', { minutes: env.refresh_interval_minutes }) }}</p>
    <dl>
      <div><dt>{{ t('env.version') }}</dt><dd>{{ env.version }}</dd></div>
      <div><dt>{{ t('env.dbPath') }}</dt><dd>{{ env.database_path }}</dd></div>
      <div><dt>{{ t('env.cacheTtl') }}</dt><dd>{{ env.cache_ttl_hours }}</dd></div>
      <div><dt>{{ t('env.refreshInterval') }}</dt><dd>{{ env.refresh_interval_minutes }}</dd></div>
      <div><dt>{{ t('env.metadataTtl') }}</dt><dd>{{ env.metadata_ttl_days }}</dd></div>
      <div><dt>{{ t('env.defaultExchange') }}</dt><dd>{{ env.default_exchange }}</dd></div>
      <div>
        <!--
          Der Beitext stand vorher als Dauertext unter dem Wert und drückte die
          Zeile auseinander. Als Hinweis am Begriff steht er da, wo die Frage
          entsteht — und nur dann, wenn sie gestellt wird.
        -->
        <dt class="env__term">
          {{ t('env.strictExchange') }}
          <InfoHint :text="t('env.strictExchangeHint')" more-tab="exchanges" />
        </dt>
        <dd>{{ env.strict_exchange ? t('env.yes') : t('env.no') }}</dd>
      </div>
      <div><dt>{{ t('env.hostPort') }}</dt><dd>{{ env.host }}:{{ env.port }}</dd></div>
      <div><dt>{{ t('env.openfigiKeySet') }}</dt><dd>{{ env.openfigi_key_set ? t('env.yes') : t('env.no') }}</dd></div>
    </dl>
    <i18n-t keypath="env.sourceNote" tag="p" class="hint source-note">
      <template #example>
        <a :href="ENV_EXAMPLE_URL" target="_blank" rel="noopener noreferrer">.env.example</a>
      </template>
    </i18n-t>
  </section>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.env {
  dl { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 0.9rem 1.5rem; }
  div { display: flex; flex-direction: column; gap: 0.15rem; }
  dt { @include caption-label; }
  // `anywhere`: Ein langer Datenbankpfad hat keine Umbruchstelle und zöge die Seite am Handy in die Breite.
  dd { margin: 0; font-weight: 600; font-family: $font-mono; font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
  // Begriff und Fragezeichen in einer Zeile, das „?" auf der Grundlinie daneben.
  .env__term { display: flex; align-items: center; gap: 0.35rem; }
  .source-note { margin: 1.25rem 0 0; }
}
</style>
