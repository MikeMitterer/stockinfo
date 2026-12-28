import { flushPromises, mount } from '@vue/test-utils'
import { NSelect } from 'naive-ui'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import IndexHelpPanel from '../../src/components/IndexHelpPanel.vue'
import Toolbar from '../../src/components/Toolbar.vue'
import { i18n } from '../../src/i18n'
import { CUSTOM_INDEX } from '../../src/utils/indexCatalog'

let writeText: ReturnType<typeof vi.fn>

beforeEach(() => {
  i18n.global.locale.value = 'de'
  writeText = vi.fn().mockResolvedValue(undefined)
  vi.stubGlobal('navigator', { clipboard: { writeText } })
})

afterEach(() => vi.unstubAllGlobals())

function mountPanel() {
  return mount(IndexHelpPanel, { global: { plugins: [i18n] } })
}

type Panel = ReturnType<typeof mountPanel>

async function choose(panel: Panel, value: string): Promise<void> {
  await panel.get(`input[type="radio"][value="${value}"]`).setValue()
}

async function chooseIndex(panel: Panel, code: string): Promise<void> {
  panel.getComponent(NSelect).vm.$emit('update:value', code)
  await flushPromises()
}

const symbolOf = (panel: Panel) => panel.get('.index-builder__symbol').text()
const statusOf = (panel: Panel) => panel.get('.index-builder__status').text()

describe('IndexHelpPanel', () => {
  it('beginnt mit den Indizes, die eine lange Kursreihe haben', async () => {
    const panel = mountPanel()

    const entries = panel.findAll('.index-help__groups section')[0].findAll('li').map((entry) => entry.text())
    expect(entries).toHaveLength(7)
    expect(entries[0]).toContain('MSCI World')
    expect(entries[0]).toContain('USD · Kurse ab 1972')
    expect(entries.filter((entry) => entry.includes('mit Dividenden'))).toEqual([
      expect.stringContaining('^990500-EUR-NETR'),
    ])

    await panel.get('.index-help__groups button[aria-label="^990100-USD-STRD kopieren"]').trigger('click')
    expect(writeText).toHaveBeenCalledWith('^990100-USD-STRD')
  })

  it('hält den Baukasten eingeklappt und sagt vorab, was er meist liefert', () => {
    const details = mountPanel().get('details')

    expect(details.attributes('open')).toBeUndefined()
    expect(details.find('.index-builder').exists()).toBe(true)
    expect(details.get('summary').text()).toContain('meisten Kombinationen')
  })

  it('zeigt im Baukasten zuerst den MSCI World und seine lange Kursreihe', () => {
    const panel = mountPanel()

    expect(symbolOf(panel)).toBe('^990100-USD-STRD')
    expect(statusOf(panel)).toContain('1972')
  })

  it('setzt das Kürzel aus Index, Währung und Variante zusammen', async () => {
    const panel = mountPanel()

    await chooseIndex(panel, '990500')
    await choose(panel, 'EUR')
    await choose(panel, 'NETR')

    expect(symbolOf(panel)).toBe('^990500-EUR-NETR')
    expect(statusOf(panel)).toContain('1998')
  })

  it('sagt, wenn es nur den aktuellen Kurs oder gar nichts gibt', async () => {
    const panel = mountPanel()

    await choose(panel, 'NETR')
    expect(statusOf(panel)).toContain('Nur der aktuelle Kurs')

    await choose(panel, 'EUR')
    expect(statusOf(panel)).toContain('keinen Kurs')
  })

  it('führt mit einem Klick zur Kombination mit langer Kursreihe', async () => {
    const panel = mountPanel()
    await choose(panel, 'EUR')

    await panel.get('.index-builder__suggestion').trigger('click')

    expect(symbolOf(panel)).toBe('^990100-USD-STRD')
  })

  it('nimmt eine eigene Nummer an und behauptet nichts über ihre Kurse', async () => {
    const panel = mountPanel()
    await chooseIndex(panel, CUSTOM_INDEX)
    expect(panel.find('.index-builder__symbol').exists()).toBe(false)

    await panel.get('.index-builder__number input').setValue('705130')

    expect(symbolOf(panel)).toBe('^705130-USD-STRD')
    expect(statusOf(panel)).toContain('Nicht geprüft')
  })

  it('erkennt eine gemessene Nummer auch, wenn sie von Hand eingegeben ist', async () => {
    const panel = mountPanel()
    await chooseIndex(panel, CUSTOM_INDEX)

    await panel.get('.index-builder__number input').setValue('891800')

    expect(statusOf(panel)).toContain('Nur der aktuelle Kurs')
    expect(panel.get('.index-builder__parts').text()).toContain('MSCI Emerging Markets')
  })

  it('kopiert das fertige Kürzel und bestätigt es', async () => {
    const panel = mountPanel()
    const button = panel.get('.index-builder .copy-button button')
    expect(button.attributes('aria-label')).toBe('^990100-USD-STRD kopieren')

    await button.trigger('click')
    await flushPromises()

    expect(writeText).toHaveBeenCalledWith('^990100-USD-STRD')
    expect(panel.get('.index-builder .copy-button [role="status"]').text()).toBe('kopiert ✓')
  })

  it('nimmt die Bestätigung zurück, sobald sich das Kürzel ändert', async () => {
    const panel = mountPanel()
    await panel.get('.index-builder .copy-button button').trigger('click')
    await flushPromises()

    await choose(panel, 'GBP')

    expect(panel.get('.index-builder .copy-button [role="status"]').text()).toBe('')
  })

  it('sagt es, wenn das Kopieren scheitert', async () => {
    writeText.mockRejectedValue(new Error('denied'))
    document.execCommand = vi.fn().mockReturnValue(false)
    const panel = mountPanel()

    await panel.get('.index-builder .copy-button button').trigger('click')
    await flushPromises()

    expect(panel.get('.index-builder .copy-button [role="status"]').text()).toContain('von Hand')
  })

  it('kopiert auch die Kürzel der weiteren Indizes', async () => {
    const panel = mountPanel()

    await panel.get('button[aria-label="^GDAXI kopieren"]').trigger('click')

    expect(writeText).toHaveBeenCalledWith('^GDAXI')
  })
})

describe('Toolbar', () => {
  it('führt mit dem Fragezeichen am Eingabefeld zur Hilfeseite', () => {
    const toolbar = mount(Toolbar, { props: { busy: false }, global: { plugins: [i18n] } })

    expect(toolbar.find('a[href="#/help"]').exists()).toBe(true)
  })
})
