<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { NButton } from 'naive-ui'

/** Zwei Symbole neben „Assets“: alle Gruppen einklappen und alle ausklappen. */
const emit = defineEmits<{
  (event: 'collapse'): void
  (event: 'expand'): void
}>()

const { t } = useI18n()
</script>

<template>
  <span class="group-actions">
    <NButton
      class="group-actions__button"
      quaternary
      size="tiny"
      :title="t('table.collapseAllGroups')"
      :aria-label="t('table.collapseAllGroups')"
      @click="emit('collapse')"
    >
      <template #icon>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="3" y="3" width="14" height="14" rx="2" />
          <path d="M21 8v10a3 3 0 0 1-3 3H8M7 10h6" />
        </svg>
      </template>
    </NButton>
    <NButton
      class="group-actions__button"
      quaternary
      size="tiny"
      :title="t('table.expandAllGroups')"
      :aria-label="t('table.expandAllGroups')"
      @click="emit('expand')"
    >
      <template #icon>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
          stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="3" y="3" width="14" height="14" rx="2" />
          <path d="M21 8v10a3 3 0 0 1-3 3H8M7 10h6M10 7v6" />
        </svg>
      </template>
    </NButton>
  </span>
</template>

<style scoped lang="scss">
.group-actions {
  @include row(0);

  // Die Höhe für Finger kommt aus base.scss; ein reines Symbol braucht auch
  // die Breite.
  @media (pointer: coarse) {
    &__button { width: 44px; }
  }
}
</style>
