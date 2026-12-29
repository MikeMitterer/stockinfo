<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import { manualValue, overrideState, sourceProvides } from '../composables/useOverrides'
import { TWO_DECIMALS } from '../utils/numberFormat'
import type { InstrumentSummary } from '../types'

/**
 * Eine Kennzahl der Übersicht, rein anzeigend — die lesende Hälfte von T-09.
 *
 * Zeigt den **wirksamen** Wert und, falls von Hand nachgetragen oder von der
 * Quelle verdeckt, das Merkmal daneben. Gepflegt wird nicht mehr hier,
 * sondern in der aufklappbaren Zeile (Task 8) — deshalb ohne Umschalter, ohne
 * Eingabefeld, ohne `commit`-Event.
 *
 * Gepflegt wird über `OpenDetails`/`DetailEditor`; der ältere `MetricEditor`
 * ist seit T-141 entfernt (Entscheidung q-9). Ein Feld, das nicht in `details`
 * steht, gilt für diese Gattung nicht und zeigt den Platzhalter.
 */
const props = defineProps<{
  item: InstrumentSummary
  field: 'ter' | 'volatility' | 'accumulating'
}>()

const { t, n } = useI18n()

const applicable = computed(() => Object.hasOwn(props.item.details, props.field))
const state = computed(() => applicable.value ? overrideState(props.item, props.field) : null)

/** Der wirksame Wert — das, was die Zelle zeigt. */
const value = computed(() => applicable.value ? props.item[props.field] : null)

/**
 * Kommt der gezeigte Wert wirklich aus der Quelle — nicht aus der Eingabe?
 *
 * Über `sourceProvides()` statt einer eigenen Fassung der Vorrang-Regel
 * (Nacharbeit Sichtprüfung, I4).
 */
const fromSource = computed(() => applicable.value && sourceProvides(props.item, props.field))

/**
 * Der Wert als Text: Zahlen als Prozent, Wahrheitswerte als Ja oder Nein.
 *
 * Zahlen immer mit zwei Nachkommastellen, und über `n()` statt `toFixed`. Zwei Gründe:
 * Die Spalte trägt `tabular-nums` und richtet sich nur aus, wenn jede Zahl
 * gleich viele Stellen hat. Und `toFixed` schreibt einen Punkt, auch wenn die
 * Oberfläche deutsch ist.
 */
function format(raw: number | boolean): string {
  if (typeof raw === 'boolean') return t(raw ? 'table.yes' : 'table.no')
  return t('common.percent', { value: n(raw, TWO_DECIMALS) })
}

const display = computed(() => value.value === null ? t('common.noValue') : format(value.value))

/** Der eingetragene Wert als Text — für den Hinweis, wenn die Quelle ihn verdeckt. */
const manualAsText = computed(() => {
  const raw = manualValue(props.item, props.field)
  return raw === null ? '' : format(raw)
})

const markTitle = computed(() => {
  if (state.value === 'manual') return t('overrides.markManual')
  if (state.value === 'shadowed') return t('overrides.markShadowed', { value: manualAsText.value })
  return ''
})
</script>

<template>
  <span
    class="metric"
    :class="`metric--${state ?? 'plain'}`"
    :title="fromSource ? t('overrides.fromSource') : undefined"
  >
    <span class="metric__static" :class="{ 'metric__static--fixed': field === 'accumulating' }">
      <template v-if="field === 'accumulating'">
        <span v-if="value !== null" class="badge metric__badge" :class="{ 'metric__badge--yes': value }">
          {{ display }}
        </span>
        <span v-else class="metric__empty">{{ display }}</span>
      </template>
      <template v-else>{{ display }}</template>
    </span>

    <!--
      Das Merkmal ist bewusst klein und trägt seinen Sinn im Titel: Farbe allein
      trüge die Aussage nicht, und ein „?"-Hinweis in jeder Zelle wären bei
      fünfzehn Zellen fünfzehn Fragezeichen.

      Es liegt **außerhalb** des Flusses, rechts neben dem Wert im Innenabstand
      der Zelle. Als Flex-Kind kostete es Breite, und zwar nur in markierten
      Zeilen — der Wert rutschte dort nach links. Platz dafür zu reservieren
      behob das zwar zeilenweise, verschob aber die ganze Spalte gegen ihren
      Kopf: Gemessen endete „TER" bei 826 und die Zahl darunter bei 810, das
      Prozentzeichen stand also unter dem T.

      Ohne Breite stimmt beides: Zeilen untereinander und Spalte gegen Kopf.
    -->
    <span
      v-if="state"
      class="metric__mark"
      :title="markTitle"
      aria-hidden="true"
      >•</span
    >
    <span v-if="state" class="visually-hidden">{{ markTitle }}</span>
  </span>
</template>

<style scoped lang="scss">
@use '../styles/variables' as *;

.metric {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 0.2rem;
  justify-content: flex-end;

  /* In der Thes.-Spalte eine feste Breite — sonst wandert die Spalte, je
     nachdem wie breit „Ja"/„Nein"/„—" ausfallen. In den Zahlenspalten
     unnötig: Die sind rechtsbündig. */
  &__static--fixed {
    display: inline-flex;
    justify-content: center;
    min-width: 2.75rem;
  }

  /*
   * Der Platzhalter trägt dieselbe Schrift, egal in welcher Spalte er steht.
   * Nicht jede Spalte ist `mono`; ein proportionaler Bindestrich ist schmaler,
   * und nebeneinander sähen zwei Platzhalter nach zwei Zeichen aus.
   */
  &__empty {
    color: $color-muted;
    font-family: $font-mono;
  }

  // Farben der globalen .badge-Pill für „Ja" und „Nein".
  &__badge {
    color: $color-muted;
    background: $color-surface-2;

    &--yes { color: $color-accent; background: token(--accent, 0.15); }
  }

  /*
   * Hängt rechts neben dem Wert, im Innenabstand der Zelle — ohne Breite.
   * Nur so bleiben Zeilen mit und ohne Merkmal auf derselben Kante, und die
   * Spalte bleibt bündig mit ihrem Kopf.
   */
  &__mark {
    position: absolute;
    top: 50%;
    left: 100%;
    margin-left: 0.15rem;
    font-size: 0.7rem;
    line-height: 1;
    transform: translateY(-50%);
  }

  // Der Wert kommt von Hand — das Merkmal trägt die Akzentfarbe.
  &--manual &__mark { color: $color-accent; }

  // Es gibt einen Wert, aber die Quelle überstimmt ihn — leiser.
  &--shadowed &__mark { color: $color-muted; }
}
</style>
