<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import {
  UxAboutPanel,
  UxLanguagePicker,
  UxSettingsTabs,
  type AboutLink,
  type AboutProvider,
  type SettingsTabItem,
} from '@mmit/ux-foundation'

import { FINANCIAL_CONTENT_URL, LICENSING_URL, MANGOLILA_URL } from '../config'
import { LOCALES, setLanguage, type LocaleKey } from '../i18n'
import { localeSettings } from '../i18n/locales'
import { SETTINGS_TABS } from '../composables/useHashTab'
import type { EnvInfo, SettingsTab } from '../types'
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

const aboutParagraphs = computed(() => [t('about.intro'), t('about.data'), t('about.use'), t('about.legal')])
const aboutLinks = computed<AboutLink[]>(() => [
  { label: t('about.licenseLink'), href: localeSettings(locale.value).licenseUrl },
  { label: t('about.licensingLink'), href: LICENSING_URL },
  { label: t('about.financialContentLink'), href: FINANCIAL_CONTENT_URL },
])
const aboutProvider = computed<AboutProvider>(() => ({
  name: t('about.providerName'),
  address: [t('about.providerStreet'), t('about.providerCity'), t('about.providerCountry')],
  website: { label: t('about.websiteLink'), href: MANGOLILA_URL },
  logo: {
    light: `${import.meta.env.BASE_URL}mangolila-logo-light.png`,
    dark: `${import.meta.env.BASE_URL}mangolila-logo-dark.png`,
  },
}))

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
        <UxAboutPanel
          class="card"
          :title="t('about.title')"
          :paragraphs="aboutParagraphs"
          :links="aboutLinks"
          :provider="aboutProvider"
        />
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
