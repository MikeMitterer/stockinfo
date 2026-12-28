import { flushPromises, mount } from '@vue/test-utils'
import { NSelect } from 'naive-ui'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick } from 'vue'

import InfoHint from '../../src/components/InfoHint.vue'
import InstrumentsTable from '../../src/components/InstrumentsTable.vue'
import { useTableSort } from '../../src/composables/useTableSort'
import { i18n } from '../../src/i18n'
import { makeInstrument } from '../fixtures/instrument'
import type { DetailDefinition, InstrumentSummary } from '../../src/types'

const base = makeInstrument()
const instruments = [base, makeInstrument({ symbol: 'VGWL.DE', name: 'Vanguard FTSE All-World' })]

/** Setzt die Viewport-Breite für useIsCompact. */
function stubMatchMedia(compact: boolean) {
  vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({
    matches: compact, media: '',
    addEventListener: () => {}, removeEventListener: () => {},
  }))
}

/** Ein Feldkatalog mit einem Textfeld — damit der Detailbereich ein Auswahlfeld zeigt. */
function stubFieldCatalog() {
  const provider: DetailDefinition = {
    name: 'provider', kind: 'text', unit: null, label_en: 'Provider', label_de: 'Anbieter',
    overridable: true, minimum: null, maximum: null, currency_required: false,
  }
  vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(
    new Response(JSON.stringify({ details: [provider] }), {
      status: 200, headers: { 'Content-Type': 'application/json' },
    }),
  )))
}

/** Öffnet den Detailbereich der ersten Zeile und wartet auf den Feldkatalog. */
async function openWithSelection() {
  stubMatchMedia(false)
  stubFieldCatalog()
  const wrapper = mountTable()
  await wrapper.get('.row-toggle').trigger('click')
  await flushPromises()
  return wrapper
}

function mountTable(rows: InstrumentSummary[] = instruments) {
  return mount(InstrumentsTable, {
    props: {
      instruments: rows, selectedSymbol: null, refreshingSymbol: null, savingSymbol: null,
      extraetfEtfUrl: '', extraetfStockUrl: '', yahooUrl: '',
    },
    global: { plugins: [i18n] },
  })
}

beforeEach(() => {
  i18n.global.locale.value = 'de'
  // sortKey/direction sind Modul-Level-Singletons — zwischen Tests zurücksetzen,
  // sonst hängt eine Sortierung aus einem früheren Test nach.
  useTableSort().setSortKey(null)
})
afterEach(() => {
  vi.unstubAllGlobals()
})

describe('InstrumentsTable — Darstellung nach Breite', () => {
  it('zeigt ab md die Tabelle und keine Karten', () => {
    stubMatchMedia(false)
    const wrapper = mountTable()
    expect(wrapper.find('table').exists()).toBe(true)
    expect(wrapper.findAll('.icard')).toHaveLength(0)
  })

  it('zeigt unter md Karten und keine Tabelle', () => {
    stubMatchMedia(true)
    const wrapper = mountTable()
    expect(wrapper.find('table').exists()).toBe(false)
    expect(wrapper.findAll('.icard')).toHaveLength(2)
  })

  it('bietet unter md eine Sortier-Auswahl', () => {
    stubMatchMedia(true)
    const wrapper = mountTable()
    expect(wrapper.find('.tsort__select').exists()).toBe(true)
    // Richtungsknopf erst sichtbar, sobald tatsächlich sortiert wird (s.u.)
    expect(wrapper.find('.tsort__dir').exists()).toBe(false)
  })

  it('trägt einen zugänglichen Namen — ein Feld ohne Namen ist keins', () => {
    stubMatchMedia(true)
    const wrapper = mountTable()

    expect(wrapper.findComponent(NSelect).attributes('aria-label')).toBe('Sortieren nach')
  })

  it('bietet den Leerlauf als erste Wahl — sonst ließe sich Sortieren nicht abschalten', () => {
    stubMatchMedia(true)
    const wrapper = mountTable()
    const options = wrapper.findComponent(NSelect).props('options')!

    expect(options[0]).toEqual({ value: '', label: 'Ohne Sortierung' })
  })

  it('steht ohne aktive Sortierung auf dem Leerlauf', () => {
    stubMatchMedia(true)
    const wrapper = mountTable()

    expect(wrapper.findComponent(NSelect).props('value')).toBe('')
  })

  it('übernimmt die gewählte Spalte', async () => {
    stubMatchMedia(true)
    const wrapper = mountTable()

    wrapper.findComponent(NSelect).vm.$emit('update:value', 'name')
    await wrapper.vm.$nextTick()

    expect(wrapper.findComponent(NSelect).props('value')).toBe('name')
    expect(wrapper.find('.tsort__dir').exists()).toBe(true)
  })

  it('Richtungsknopf ist ohne aktive Sortierung nicht vorhanden', () => {
    stubMatchMedia(true)
    const wrapper = mountTable()
    expect(wrapper.find('.tsort__dir').exists()).toBe(false)
  })

  it('Wahl des Leerlaufs setzt eine aktive Sortierung zurück', async () => {
    stubMatchMedia(true)
    const wrapper = mountTable()
    const selection = wrapper.findComponent(NSelect)

    selection.vm.$emit('update:value', 'name')
    await wrapper.vm.$nextTick()
    expect(window.localStorage.getItem('stockinfo-sort')).not.toBeNull()

    selection.vm.$emit('update:value', '')
    await wrapper.vm.$nextTick()

    expect(wrapper.findComponent(NSelect).props('value')).toBe('')
    expect(wrapper.find('.tsort__dir').exists()).toBe(false)
  })

  it('reicht select aus einer Karte nach oben durch', async () => {
    stubMatchMedia(true)
    const wrapper = mountTable()
    await wrapper.find('.icard__head').trigger('click')
    expect(wrapper.emitted('select')).toHaveLength(1)
  })

  it('zeigt den Leerzustand unabhängig von der Breite', () => {
    stubMatchMedia(true)
    const wrapper = mount(InstrumentsTable, {
      props: {
        instruments: [], selectedSymbol: null, refreshingSymbol: null, savingSymbol: null,
        extraetfEtfUrl: '', extraetfStockUrl: '', yahooUrl: '',
      },
      global: { plugins: [i18n] },
    })
    expect(wrapper.find('.empty').exists()).toBe(true)
  })
})

describe('InstrumentsTable — Datenhinweis', () => {
  const germanStart = 'Die angezeigten Kurse und Kennzahlen können verzögert'
  const englishStart = 'Displayed prices and metrics may be delayed'

  /**
   * Prüft genau einen Hinweis direkt nach der Assets-Karte und nicht in ihr.
   *
   * @param wrapper - Gemountete Assets-Übersicht.
   * @returns Kein Rückgabewert; fehlgeschlagene Erwartungen werfen einen Fehler.
   */
  function expectNoticeBelowCard(wrapper: ReturnType<typeof mountTable>) {
    const notices = wrapper.findAll('.table-notice')

    expect(notices).toHaveLength(1)
    expect(notices[0].text()).toContain(germanStart)
    expect(notices[0].element.previousElementSibling?.matches('.table.card')).toBe(true)
    expect(wrapper.find('.table.card .table-notice').exists()).toBe(false)
  }

  it('steht breit genau einmal direkt unter der Tabellenkarte, nicht in ihr', () => {
    stubMatchMedia(false)

    expectNoticeBelowCard(mountTable())
  })

  it('steht schmal genau einmal unter der Kartenliste, nicht in einer Karte', () => {
    stubMatchMedia(true)
    const wrapper = mountTable()

    expectNoticeBelowCard(wrapper)
    expect(wrapper.find('.icard .table-notice').exists()).toBe(false)
  })

  it('fehlt bei leerer Übersicht', () => {
    stubMatchMedia(false)
    const wrapper = mountTable([])

    expect(wrapper.find('.table-notice').exists()).toBe(false)
  })

  it('folgt dem Sprachwechsel ohne Neuaufbau', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()

    i18n.global.locale.value = 'en'
    await nextTick()
    expect(wrapper.find('.table-notice').text()).toContain(englishStart)

    i18n.global.locale.value = 'de'
    await nextTick()
    expect(wrapper.find('.table-notice').text()).toContain(germanStart)
  })
})

/*
 * Konflikt gelöst wie im Plan festgehalten: Die Zeile öffnet weiterhin das
 * Chart (`@click`), nur Caret und Symbol klinken sich mit `@click.stop` aus und
 * öffnen stattdessen den Detailbereich.
 */
describe('InstrumentsTable — Detailbereich', () => {
  it('öffnet den Detailbereich beim Klick auf das Symbol, ohne das Chart zu öffnen', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()

    await wrapper.get('.sym .row-toggle').trigger('click')

    expect(wrapper.emitted('select')).toBeUndefined()
    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(true)
  })

  it('öffnet beim Klick auf den Namen das Diagramm und keine Details', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()

    await wrapper.get('.name .row-toggle').trigger('click')

    expect(wrapper.emitted('select')).toEqual([[base]])
    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(false)
  })

  /*
   * Sichtprüfung: Caret und Symbol öffnen die Zeile zwar, aber ohne sichtbares
   * Merkmal sieht man ihnen das nicht an — „Klick auf das Symbol ist zu wenig
   * intuitiv". Der Pfeil steht deshalb vorne in der Zeile, wie ihn die
   * Kartenliste unter `md` längst zeigt (`InstrumentCard.vue`).
   */
  it('zeigt vorne in der Zeile einen Pfeil', () => {
    // Ob er auf- oder zugeklappt zeigt, ist Sache des Fundaments (`UxCaret`);
    // dass der Zustand stimmt, belegt `aria-expanded` im Test darunter.
    stubMatchMedia(false)
    const wrapper = mountTable()

    expect(wrapper.get('.instrument-row').find('td:first-child .ux-caret').exists()).toBe(true)
  })

  it('markiert den geöffneten Zustand am Knopf', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()
    const toggle = wrapper.get('.row-toggle')

    expect(toggle.attributes('aria-expanded')).toBe('false')
    await toggle.trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('true')
  })

  it('schließt den Detailbereich beim erneuten Klick', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()
    const toggle = wrapper.get('.row-toggle')

    await toggle.trigger('click')
    await toggle.trigger('click')

    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(false)
  })

  /*
   * Die Teststrategie der Spec verlangt Escape als Ausweg. Bisher gab es
   * keinen Tastatur-Handler: Wer den Detailbereich per Tastatur geöffnet hatte,
   * kam nur wieder heraus, indem er zum selben Knopf zurücktabbte.
   */
  it('schließt den Detailbereich mit Escape', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()

    await wrapper.get('.row-toggle').trigger('click')
    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(true)

    await wrapper.get('.table').trigger('keydown.esc')

    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(false)
  })

  /*
   * Im Browser gemessen, nicht in jsdom gefunden: Naive UI ruft bei Escape
   * **kein** `preventDefault()`. Der `defaultPrevented`-Wächter greift damit
   * nicht, und ein Escape aus der offenen Auswahlliste nahm Liste und
   * Detailbereich auf einmal weg — wer bei „Fondsdomizil" danebentippte, verlor
   * die ganze Zeile.
   *
   * Ob die Liste offen ist, steht als `n-base-selection--active` am Feld
   * (gemessen: geschlossen trägt es die Klasse nicht).
   */
  it('lässt den Detailbereich offen, wenn Escape die offene Auswahlliste schließt', async () => {
    const wrapper = await openWithSelection()

    const selection = wrapper.get('.drilldown .n-base-selection')
    selection.element.classList.add('n-base-selection--active')

    /*
     * Naive schließt seine Liste in der **Ziel-Phase** — im Browser gemessen:
     * Beim Capture trägt das Feld noch `--active`, beim Bubble nicht mehr.
     * Genau daran scheiterte der erste Versuch, der die Klasse erst oben am
     * Wurzelelement prüfte: in jsdom grün, im Browser wirkungslos. Der
     * Listener hier stellt dieses Wegnehmen nach, damit der Test dieselbe
     * Reihenfolge sieht wie der Browser.
     */
    selection.element.addEventListener('keydown', () => {
      selection.element.classList.remove('n-base-selection--active')
    })

    await selection.trigger('keydown.esc')

    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(true)
  })

  /*
   * Die Gegenrichtung, und der Grund, warum nicht einfach jedes Escape aus
   * einem Auswahlfeld verschluckt wird: Ist die Liste zu, ist die Taste
   * wieder Sache des Detailbereichs. Sonst käme man mit dem Fokus im Feld gar
   * nicht mehr per Tastatur heraus — zweimal Escape, und nichts passiert.
   */
  it('schließt den Detailbereich, wenn Escape aus einer geschlossenen Auswahlliste kommt', async () => {
    const wrapper = await openWithSelection()

    await wrapper.get('.drilldown .n-base-selection').trigger('keydown.esc')

    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(false)
  })

  /*
   * Escape aus einem Bedienelement heraus, das die Taste selbst schon
   * verarbeitet hat (`UxInlineNumber` verwirft damit seinen Entwurf), darf die
   * Detailbereich **nicht** zusätzlich zuklappen — sonst verliert man mit einem
   * Tastendruck zwei Dinge auf einmal. Erkannt an `defaultPrevented`.
   */
  it('lässt den Detailbereich offen, wenn ein Bedienelement Escape schon verarbeitet hat', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()

    await wrapper.get('.row-toggle').trigger('click')

    // Nachgestellt wie in echt: Das Bedienelement im Detailbereich ist das Ziel
    // und ruft `preventDefault()`, bevor das Ereignis zur Tabelle hochsteigt.
    const detailsElement = wrapper.get('.details-row').element
    detailsElement.addEventListener('keydown', (event) => event.preventDefault())
    detailsElement.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }),
    )
    await nextTick()

    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(true)
  })

  it('öffnet weiterhin das Chart bei einem Klick außerhalb von Symbol und Name', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()

    await wrapper.get('.instrument-row').trigger('click')

    expect(wrapper.emitted('select')).toHaveLength(1)
    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).exists()).toBe(false)
  })

  it('spannt den Detailbereich über alle Spalten der Kopfzeile', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()

    await wrapper.get('.row-toggle').trigger('click')

    const headCount = wrapper.findAll('thead th').length
    expect(wrapper.get('.details-row td').attributes('colspan')).toBe(String(headCount))
  })

  it('reicht ein override aus dem Detailbereich mit dem betroffenen Instrument nach oben durch', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()
    await wrapper.get('.row-toggle').trigger('click')

    const drilldown = wrapper.findComponent({ name: 'InstrumentDrilldown' })
    drilldown.vm.$emit('commit', { provider: 'Vanguard' })

    expect(wrapper.emitted('override')?.[0]?.[0]).toEqual({
      item: base,
      patch: { provider: 'Vanguard' },
    })
  })

  it('reicht fieldOptions unverändert an den Detailbereich durch', async () => {
    stubMatchMedia(false)
    const wrapper = mount(InstrumentsTable, {
      props: {
        instruments, selectedSymbol: null, refreshingSymbol: null, savingSymbol: null,
        extraetfEtfUrl: '', extraetfStockUrl: '', yahooUrl: '',
        fieldOptions: { provider: ['Vanguard', 'iShares'] },
      },
      global: { plugins: [i18n] },
    })
    await wrapper.get('.row-toggle').trigger('click')

    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).props('fieldOptions')).toEqual({
      provider: ['Vanguard', 'iShares'],
    })
  })

  /*
   * Fix-Runde 1: `fieldOptions` kam am Tabellen-Detailbereich an, aber nicht
   * an die Karten — der `InstrumentCard`-Aufruf im kompakten Zweig hatte
   * keine `field-options`-Bindung. Der Test oben hätte das nie auffangen
   * können, weil er ausschließlich Desktop (`stubMatchMedia(false)`) prüft.
   * Dieser Test führt denselben Nachweis **durch `InstrumentsTable` im
   * kompakten Zustand** — der einzige Weg, den fehlenden Draht zu sehen.
   */
  it('reicht fieldOptions auch über die Kartenliste bis zum Detailbereich durch (mobil)', async () => {
    stubMatchMedia(true)
    const wrapper = mount(InstrumentsTable, {
      props: {
        instruments, selectedSymbol: null, refreshingSymbol: null, savingSymbol: null,
        extraetfEtfUrl: '', extraetfStockUrl: '', yahooUrl: '',
        fieldOptions: { provider: ['Vanguard', 'iShares'] },
      },
      global: { plugins: [i18n] },
    })

    await wrapper.get('.icard__toggle').trigger('click')

    expect(wrapper.findComponent({ name: 'InstrumentDrilldown' }).props('fieldOptions')).toEqual({
      provider: ['Vanguard', 'iShares'],
    })
  })

  it('verknüpft den Symbol-Knopf per aria-controls mit der tatsächlichen Detailbereich-Zeile', async () => {
    stubMatchMedia(false)
    const wrapper = mountTable()
    const toggle = wrapper.get('.row-toggle')

    await toggle.trigger('click')

    // Attribut-Selektor statt `#id`: Das Symbol enthält einen Punkt
    // („APC.DE"), den ein `#id`-Selektor als Klassentrenner läse.
    const controlsId = toggle.attributes('aria-controls')
    expect(controlsId).toBeTruthy()
    expect(wrapper.find(`[id="${controlsId}"]`).classes()).toContain('details-row')
  })
})

describe('InstrumentsTable · Identitätsformen', () => {
  it('bietet dem Währungspaar keinen ISIN-Editor, sondern eine Erklärung', () => {
    // **Codex `#5` aus Runde 5**, dasselbe wie in der Karte: Eine Coin hat
    // keine ISIN, und ein Editor dort liefe gegen den `CHECK` der Datenbank.
    // Beide Ansichten zeigen dieselbe Spalte — geprüft werden deshalb beide,
    // sonst deckt die eine den Fehler der anderen zu.
    stubMatchMedia(false)
    const pair = makeInstrument({
      symbol: 'BTC-EUR',
      identity: { kind: 'pair', base: 'BTC', quote_currency: 'EUR' },
    })

    const wrapper = mountTable([pair])

    expect(wrapper.find('.isin__add').exists()).toBe(false)
    // Ein Strich wie in jeder anderen leeren Zelle, der Grund daneben. Ein
    // sichtbarer Erklaertext bestimmt die Spaltenbreite fuer alle Zeilen.
    // **`.isin-cell .dim`, nicht `.dim`.** Die Zelle selbst traegt die Klasse
    // auch; ein zu weiter Selektor findet das `td` und prueft dessen Titel,
    // den es nie gab.
    // Der Strich ist still; der Grund steht **einmal** am Spaltenkopf. Ein
    // Hinweis in jeder Zelle erklaert beim ersten Mal etwas und stoert danach.
    expect(wrapper.find('.isin-cell .dim').text()).toBe(i18n.global.t('common.noValue'))
    expect(
      wrapper.findAllComponents(InfoHint).map((hint) => hint.props('text')),
    ).toContain(i18n.global.t('table.noIsinReason'))
  })

  it('bietet dem Listing ohne ISIN weiterhin den Editor', () => {
    // Die Gegenprobe: Ohne sie prüfte der Fall darüber nur, dass irgendwo
    // kein Editor steht — und wäre auch grün, wenn es ihn nirgends mehr gäbe.
    stubMatchMedia(false)
    const listing = makeInstrument({ isin: null })

    const wrapper = mountTable([listing])

    expect(wrapper.find('.isin__add').exists()).toBe(true)
  })

  /*
   * Ein Papier, das nur ueber seine ISIN identifiziert ist, hat kein
   * Boersensymbol. In der Datenbank steht dort trotzdem die ISIN, weil die
   * Spalte einen Schluessel braucht — die Oberflaeche darf sie nicht als
   * Symbol ausgeben.
   */
  it('behauptet bei einer isin_only-Identitaet kein Symbol', () => {
    stubMatchMedia(false)
    const bond = makeInstrument({
      symbol: 'DE0001102531',
      identity: { kind: 'isin_only', isin: 'DE0001102531' },
    })

    const wrapper = mountTable([bond])

    expect(wrapper.find('td.sym').text()).toContain(i18n.global.t('common.noValue'))
    // Die ISIN steht in ihrer eigenen Spalte — genau einmal.
    expect(wrapper.text().match(/DE0001102531/g)).toHaveLength(1)
  })

  /*
   * Die Auszeichnung der Gattung steht **vor** den Sonderfaellen. Ein Wert,
   * den das Stylesheet nicht kennt, bekommt deshalb die neutrale Pille statt
   * gar keine — geprueft an einer Gattung ohne eigene Farbe.
   */
  it('zeichnet auch eine Gattung ohne eigene Farbe als Pille aus', () => {
    stubMatchMedia(false)
    const crypto = makeInstrument({
      symbol: 'BTC-EUR',
      type: 'crypto',
      identity: { kind: 'pair', base: 'BTC', quote_currency: 'EUR' },
    })

    const wrapper = mountTable([crypto])

    expect(wrapper.find('.badge.type').text()).toBe(i18n.global.t('instrumentTypes.crypto'))
  })

  it.each([
    ['de', 'stock', 'Aktie'],
    ['en', 'stock', 'Stock'],
    ['de', 'warrant', 'warrant'],
  ] as const)('zeigt die Gattung %s/%s als „%s“', (locale, type, expected) => {
    // Bekannte Gattungen übersetzt; eine nur von einem Plugin gemeldete bleibt
    // lesbar als Kennung statt als Katalogschlüssel `instrumentTypes.warrant`.
    stubMatchMedia(false)
    const before = i18n.global.locale.value
    i18n.global.locale.value = locale
    try {
      const wrapper = mountTable([makeInstrument({ type })])
      expect(wrapper.find('.badge.type').text()).toBe(expected)
    } finally {
      i18n.global.locale.value = before
    }
  })

})
