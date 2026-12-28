<script setup lang="ts">
import { UxCaret } from '@mmit/ux-foundation'

import { instrumentGroupLabel } from '../utils/instrumentTypes'

/** Kopf einer Gruppe der Übersicht, in Tabelle und Kartenansicht derselbe. */
defineProps<{
  /** Gattung der Gruppe; `null` für Papiere ohne Gattung. */
  type: string | null
  count: number
  collapsed: boolean
  /** ID des Bereichs, den der Kopf ein- und ausklappt. */
  controls: string
}>()

const emit = defineEmits<{ (event: 'toggle'): void }>()
</script>

<template>
  <button
    type="button"
    class="group-header"
    :class="type"
    :aria-expanded="!collapsed"
    :aria-controls="controls"
    @click="emit('toggle')"
  >
    <UxCaret class="group-header__caret" :open="!collapsed" motion="turn" />
    <span class="group-header__dot" aria-hidden="true"></span>
    <span class="group-header__label">{{ instrumentGroupLabel(type) }}</span>
    <span class="group-header__count">{{ count }}</span>
  </button>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.group-header {
  @include instrument-type-tone;
  @include row(var(--space-2));

  width: 100%;
  padding: 0.4rem 0.55rem;
  border: none;
  background: token(--type-tone, 0.08);
  color: token(--text-secondary);
  // Nicht geerbt: In der Kartenansicht umschließt ihn eine h3 mit eigener Schrift.
  font-family: var(--font-ui);
  font-size: var(--font-xs);
  font-weight: 600;
  letter-spacing: 0.05em;
  text-align: left;
  text-transform: uppercase;
  cursor: pointer;

  // Wie bei den Knöpfen in base.scss: Trefferfläche für Finger.
  @media (pointer: coarse) { min-height: 44px; }

  &:hover { color: token(--text-primary); }
  &:focus-visible { @include focus-ring(-2px); }

  &__caret { color: token(--type-tone); }

  &__dot {
    flex: none;
    width: 0.4rem;
    height: 0.4rem;
    border-radius: var(--radius-full);
    background: token(--type-tone);
  }

  &__count {
    color: $color-muted;
    font-variant-numeric: tabular-nums;
  }
}
</style>
