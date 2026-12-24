<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { UxLanguagePicker, UxSettingsTabs, type SettingsTabItem } from '@mmit/ux-foundation'

import { LOCALES, setLanguage, type LocaleKey } from '../i18n'
import { SETTINGS_TABS } from '../composables/useHashTab'
import type { EnvInfo, SettingsTab } from '../types'
import AboutPanel from './AboutPanel.vue'
import BackupsPanel from './BackupsPanel.vue'
import EnvironmentPanel from './EnvironmentPanel.vue'
import LinksPanel from './LinksPanel.vue'
import ThemesPanel from './ThemesPanel.vue'

/**
 * Die Einstellungsseite: eine Seite, darin Reiter.
 *
 * Reiter und Handy-Auswahl kommen aus dem Fundament (`UxSettingsTabs`); hier
 * steht, welche Bereiche es gibt. Der aktive Reiter bleibt über die Adresse
 * ansteuerbar (`#/settings?tab=…`) — nur so kann ein Hinweis irgendwo
 * in der App auf die zugehörige Einstellung verweisen, statt "steht irgendwo
 * in den Einstellungen" zu sagen.
 */
defineProps<{ tab: SettingsTab; env: EnvInfo | null }>()

const emit = defineEmits<{
  (event: 'update:tab', tab: SettingsTab): void
}>()

const { t, locale } = useI18n()
const tabs = computed<SettingsTabItem<SettingsTab>[]>(() => SETTINGS_TABS.map((key) => ({
  key,
  label: t(`settings.tab.${key}`),
})))
const languages = computed(() => LOCALES.map((value) => ({ value, label: t(`language.${value}`) })))
</script>

<template>
  <section class="settings">
    <h2 class="settings__title">{{ t('settings.title') }}</h2>

    <!-- „About“ steht abgesetzt: Es stellt nichts ein. -->
    <UxSettingsTabs
      :tab="tab"
      :tabs="tabs"
      :select-label="t('settings.sectionLabel')"
      separate-last
      @update:tab="emit('update:tab', $event)"
    >
      <template #appearance>
        <ThemesPanel />
      </template>

      <template #language>
        <div class="settings__lang">
          <p class="settings__hint">
            {{ t('settings.language.hint') }}
          </p>
          <UxLanguagePicker
            :model-value="locale as LocaleKey"
            :languages="languages"
            :group-label="t('language.title')"
            @update:model-value="setLanguage"
          />
        </div>
      </template>

      <template #backups>
        <BackupsPanel />
      </template>

      <template #environment>
        <EnvironmentPanel :env="env" />
      </template>

      <template #links>
        <LinksPanel />
      </template>

      <template #about>
        <AboutPanel />
      </template>
    </UxSettingsTabs>
  </section>
</template>

<style scoped lang="scss">
/*
 * Reiter und Knöpfe bringen ihre Gestaltung mit — hier bleibt nur, was diese
 * Seite ausmacht.
 */

.settings {
  &__title {
    font-family: var(--font-display);
    font-size: 1.25rem;
    font-weight: 600;
    margin: 0 0 1rem;
  }

  &__hint {
    @include muted(0.85rem);
    max-width: 72ch;
    margin: 0 0 1rem;
  }

  &__lang {
    @include stack(var(--space-3));
    align-items: flex-start;
  }
}
</style>
