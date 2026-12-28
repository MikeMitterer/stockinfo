<script setup lang="ts">
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'

import { useCopy } from '../composables/useCopy'

/** Clipboard-Icon, das einen kurzen Text kopiert und das Ergebnis daneben meldet. */
const props = defineProps<{
  /** Was in die Zwischenablage kommt; steht auch im Namen des Knopfs. */
  text: string
}>()

const { t } = useI18n()
const { outcome, copy } = useCopy()

const label = computed(() => t('copy.label', { text: props.text }))

// Die Bestätigung gilt dem kopierten Text, nicht dem, der jetzt dasteht.
watch(() => props.text, () => (outcome.value = null))
</script>

<template>
  <span class="copy-button">
    <NButton quaternary size="small" :title="label" :aria-label="label" @click="copy(text)">
      <template #icon>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="8" y="2.5" width="8" height="4" rx="1" />
          <path d="M16 4.5h2a2 2 0 0 1 2 2v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-13a2 2 0 0 1 2-2h2" />
        </svg>
      </template>
    </NButton>
    <span
      role="status"
      class="copy-button__status"
      :class="{ 'copy-button__status--failed': outcome && !outcome.ok }"
    >{{ outcome ? t(outcome.ok ? 'copy.done' : 'copy.failed') : '' }}</span>
  </span>
</template>

<style scoped lang="scss">
.copy-button {
  @include row(var(--space-1));

  &__status {
    font-size: var(--font-sm);
    color: token(--status-ok);

    &--failed { color: token(--status-out); }
  }
}
</style>
