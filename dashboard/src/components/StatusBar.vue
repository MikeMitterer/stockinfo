<script setup lang="ts">
import { computed } from 'vue'
import { MANGOLILA_URL, REPOSITORY_URL } from '../config'
import { tabHref } from '../composables/useHashTab'
import { useI18n } from 'vue-i18n'
import { UxStatusBar, type BackendState } from '@mmit/ux-foundation'

/**
 * Die Statuszeile dieser App.
 *
 * Aussehen und Aufbau liefert das Fundament (`UxStatusBar`). Hier bleibt die
 * Verdrahtung: wie der Zustand des Backends heißt und was im Kontext steht.
 */
const props = defineProps<{
  state: BackendState
  /** Version des laufenden Backends; leer, solange keine bekannt ist. */
  version: string
  /** Anzahl der geführten Papiere — der aktive Kontext dieser App. */
  instrumentCount?: number
  /** Die einsatzbereite Kurskette in Rangfolge; leer, wenn keine bekannt ist. */
  quoteChain?: string[]
}>()

const emit = defineEmits<{
  (event: 'open-status'): void
}>()

const { t } = useI18n()

/** Vor der ersten Prüfung steht dasselbe da wie während ihr. */
const stateLabel = computed(() => t(`status.${props.state === 'unknown' ? 'checking' : props.state}`))

/*
 * Der Kontext ist **eine** Zeile aus mehreren Angaben. Fehlt eine Angabe, fällt sie samt ihrem Trenner weg — ein
 * Trenner ins Leere sieht nach einem Ladefehler aus.
 */
const context = computed(() => {
  const parts: string[] = []
  if (props.instrumentCount !== undefined) {
    parts.push(
      t('status.instruments', props.instrumentCount, { named: { count: props.instrumentCount } }),
    )
  }
  const chain = props.quoteChain ?? []
  if (chain.length > 0) {
    parts.push(t('status.quoteChain', { chain: chain.join(' → ') }))
  }
  return parts.join(' · ')
})
</script>

<template>
  <UxStatusBar
    app-name="StockInfo"
    :powered-by-label="t('status.poweredBy')"
    origin-name="MangoLila"
    :origin-href="MANGOLILA_URL"
    :about-href="tabHref('settings', 'about')"
    :about-label="t('status.about')"
    :repository-href="REPOSITORY_URL"
    :repository-label="t('links.repo')"
    :context="context"
    :version="version ? t('status.version', { version }) : ''"
    :backend-state="state"
    :backend-state-label="stateLabel"
    @backend-click="emit('open-status')"
  />
</template>
