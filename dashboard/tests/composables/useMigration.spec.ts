/**
 * Tests des Zustandsautomaten vor dem Dashboard.
 *
 * Der Kern ist die Abbildung von `/ready` auf eine Lage. Sie ist der Grund,
 * warum das UI überhaupt `/ready` fragt und nicht `/migration`: Ein
 * festgeschriebener Umzug mit nicht angelaufenem Betrieb sagt dort
 * `pending: false` — das Dashboard käme hoch, und dass der Hintergrund-Abruf
 * tot ist, merkte niemand.
 */
import { afterEach, describe, expect, it, vi } from 'vitest'

import { useMigration } from '../../src/composables/useMigration'
import { translate } from '../../src/i18n'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

/** Ein leerer Bericht — „noch nie ein Umzug gelaufen". */
const NO_REPORT = { completed: false, rejected: [] }

/** Eine Vorschau mit genau einer Ablehnung. */
const PREVIEW = {
  pending: true,
  migrating: 2,
  unchanged: 0,
  rejected: [
    {
      symbol: 'VTI',
      isin: null,
      name: null,
      exchange: null,
      type: null,
      currency: null,
      reason: 'symbol_without_exchange_suffix',
      quotes: 3,
      daily_closes: 7,
    },
  ],
  lost_quotes: 3,
  lost_daily_closes: 7,
}

/**
 * Beantwortet jeden Pfad aus einer Tabelle.
 *
 * Absichtlich **nach Pfad** und nicht der Reihe nach: Ein Test, der die
 * Aufrufreihenfolge festschreibt, bricht bei jeder Umstellung, ohne dass sich
 * das Verhalten geändert hätte.
 */
function stubApi(routes: Record<string, { status?: number; body: unknown }>): ReturnType<typeof vi.fn> {
  const fetchMock = vi.fn().mockImplementation((url: string) => {
    const path = url.replace(/^https?:\/\/[^/]+/, '').split('?')[0]
    const route = routes[path]
    if (!route) return Promise.reject(new Error(`unerwarteter Pfad: ${path}`))
    return Promise.resolve(
      new Response(JSON.stringify(route.body), { status: route.status ?? 200 }),
    )
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('useMigration.check', () => {
  it('erkennt den ausstehenden Umzug und holt die Vorschau', async () => {
    stubApi({
      '/ready': { status: 503, body: { status: 'migration_pending', version: '1', database: 'ok' } },
      '/migration': { body: PREVIEW },
    })

    const { phase, preview, check } = useMigration()
    await check()

    expect(phase.value).toBe('pending')
    expect(preview.value?.rejected).toHaveLength(1)
  })

  it('lässt den Normalbetrieb durch', async () => {
    stubApi({
      '/ready': { body: { status: 'ok', version: '1', database: 'ok' } },
      '/migration/report': { body: NO_REPORT },
    })

    const { phase, check } = useMigration()
    await check()

    expect(phase.value).toBe('serving')
  })

  /*
   * **Der Grund für diesen Test.** `degraded` trägt zwei völlig verschiedene
   * Lagen, und `status` allein trennt sie nicht — das ist keine Nachlässigkeit
   * im Vertrag, sondern Absicht: Beide sagen „hier ist etwas kaputt". Wer die
   * beiden zusammenwirft, schickt den Benutzer in den falschen Ablauf: einmal
   * „Server prüfen", einmal „Betrieb erneut starten".
   */
  it('trennt den gescheiterten Betriebsstart von der toten Datenbank', async () => {
    stubApi({
      '/ready': { status: 503, body: { status: 'degraded', version: '1', database: 'ok' } },
      '/migration/report': { body: { completed: true, rejected: PREVIEW.rejected } },
    })

    const { phase, report, check } = useMigration()
    await check()

    expect(phase.value).toBe('startupFailed')
    expect(report.value?.rejected).toHaveLength(1)
  })

  it('erkennt die unerreichbare Datenbank an genau derselben Kennung', async () => {
    stubApi({
      '/ready': { status: 503, body: { status: 'degraded', version: '1', database: 'error' } },
    })

    const { phase, check } = useMigration()
    await check()

    expect(phase.value).toBe('databaseDown')
  })

  it('fragt einen anlaufenden Betrieb noch einmal', async () => {
    vi.useFakeTimers()
    const routes: Record<string, { status?: number; body: unknown }> = {
      '/ready': { status: 503, body: { status: 'starting', version: '1', database: 'ok' } },
      '/migration/report': { body: NO_REPORT },
    }
    stubApi(routes)

    const { phase, check } = useMigration()
    await check()
    expect(phase.value).toBe('starting')

    // Der Start ist inzwischen durch — die Wiederholung muss es sehen.
    routes['/ready'] = { body: { status: 'ok', version: '1', database: 'ok' } }
    await vi.runOnlyPendingTimersAsync()

    expect(phase.value).toBe('serving')
  })

  /*
   * Ein hängender Start bleibt serverseitig **dauerhaft** `starting` — er
   * wechselt nicht von selbst auf `degraded`, dazu müsste der Rückruf ja
   * zurückkehren. Ohne wachsenden Abstand liefe also für immer eine Anfrage
   * pro Sekunde gegen `/ready`, und die zählt jedes Mal die Instrumente.
   */
  it('fragt einen hängenden Start mit wachsendem Abstand nach', async () => {
    vi.useFakeTimers()
    stubApi({
      '/ready': { status: 503, body: { status: 'starting', version: '1', database: 'ok' } },
      '/migration/report': { body: NO_REPORT },
    })
    const scheduled = vi.spyOn(window, 'setTimeout')

    const { phase, check } = useMigration()
    await check()
    for (let round = 0; round < 5; round += 1) {
      await vi.advanceTimersByTimeAsync(20_000)
    }

    // Verdopplung bis zum Deckel — gemessen, nicht gezählt. Geprüft wird der
    // Anfang: Wie viele Nachfragen danach noch in die 100 Sekunden passen,
    // ist eine Frage der Testdauer, nicht des Verhaltens.
    const delays = scheduled.mock.calls.map((call) => call[1])
    expect(delays.slice(0, 6)).toEqual([1000, 2000, 4000, 8000, 10_000, 10_000])
    expect(Math.max(...(delays as number[]))).toBe(10_000)
    // Ein hängender Start bleibt ehrlich `starting` — kein stiller Wechsel.
    expect(phase.value).toBe('starting')
  })
})

describe('useMigration.confirm', () => {
  it('führt aus und zeigt den Bericht', async () => {
    stubApi({
      '/migration/confirm': { body: { completed: true, rejected: PREVIEW.rejected } },
    })

    const { phase, report, confirm } = useMigration()
    await confirm()

    expect(phase.value).toBe('done')
    expect(report.value?.rejected[0].symbol).toBe('VTI')
  })

  /*
   * Der Fall aus Übergabe 2A: Der Umzug ist festgeschrieben, der Betrieb nicht
   * angelaufen. Ihn hier als gescheitert darzustellen wäre die entgegengesetzte
   * Lüge — die Daten *sind* umgezogen, und der Bericht muss trotzdem kommen.
   */
  it('meldet den gescheiterten Betriebsstart, ohne den Umzug zu bestreiten', async () => {
    stubApi({
      '/migration/confirm': { status: 503, body: { detail: 'startup_failed' } },
      '/migration/report': { body: { completed: true, rejected: PREVIEW.rejected } },
    })

    const { phase, report, confirm } = useMigration()
    await confirm()

    expect(phase.value).toBe('startupFailed')
    expect(report.value?.rejected).toHaveLength(1)
  })

  it('nennt nach einem gescheiterten Wiederanlauf den Grund', async () => {
    stubApi({
      // Der echte Rumpf: `test_plugin_data_migration.py` prüft ihn am Server.
      '/migration/confirm': { status: 503, body: { detail: 'startup_failed' } },
      '/migration/report': { body: { completed: true, rejected: [] } },
    })

    const { phase, error, retry } = useMigration()
    await retry()

    expect(phase.value).toBe('startupFailed')
    expect(error.value).toContain(translate('migration.retryFailed'))
    expect(error.value).toContain(translate('errors.reason.startup_failed'))
  })

  /*
   * **Der Hoch-Befund aus Runde 35.** Der Wiederholungsweg lief über
   * `confirm()` und setzte damit sichtbar `confirming` — die Lage, die im
   * Bildschirm die Vorschau samt Backup-Warnung zeigt. Der Umzug ist da längst
   * festgeschrieben. Gemessen wird deshalb **während** des Aufrufs, an einer
   * angehaltenen Promise: Vorher stand hier `confirming`.
   */
  it('zeigt beim Wiederholen nie wieder den ausstehenden Umzug', async () => {
    let release: (() => void) | undefined
    const paused = new Promise<void>((resolve) => {
      release = resolve
    })

    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url.includes('/migration/confirm')) {
          await paused
          return new Response(JSON.stringify({ completed: true, rejected: [] }), { status: 200 })
        }
        return new Response(JSON.stringify(NO_REPORT), { status: 200 })
      }),
    )

    const { phase, retry } = useMigration()
    const running = retry()

    // **Während** der Start läuft — nicht davor und nicht danach.
    await Promise.resolve()
    expect(phase.value).toBe('restarting')
    expect(phase.value).not.toBe('confirming')

    release?.()
    await running
    expect(phase.value).toBe('done')
  })

  it('fällt beim gescheiterten Wiederholen nicht auf die Vorschau zurück', async () => {
    stubApi({ '/migration/confirm': { status: 500, body: 'kaputt' } })

    const { phase, retry } = useMigration()
    await retry()

    // `pending` hieße: „der Umzug steht noch aus". Er steht nicht mehr aus.
    expect(phase.value).toBe('startupFailed')
  })

  it('fragt bei 409 neu nach, statt zu raten', async () => {
    stubApi({
      '/migration/confirm': { status: 409, body: 'läuft bereits' },
      '/ready': { body: { status: 'ok', version: '1', database: 'ok' } },
      '/migration/report': { body: { completed: true, rejected: [] } },
    })

    const { phase, confirm } = useMigration()
    await confirm()

    expect(phase.value).toBe('serving')
  })
})

/*
 * Was das Gate als Fehler zeigt, kommt aus dem Katalog. Ein roher Browser- oder
 * Servertext („Failed to fetch", eine Proxy-Fehlerseite) erreicht die
 * Oberfläche nicht; einen Grund liefert nur eine bekannte Fehlerkennung.
 */
describe('useMigration: Fehlertexte aus dem Katalog', () => {
  it('zeigt bei einem Netzfehler den Katalogtext statt der Browsermeldung', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    const { phase, error, check } = useMigration()
    await check()

    expect(phase.value).toBe('databaseDown')
    expect(error.value).toBe(translate('migration.downBody'))
    expect(error.value).not.toContain('Failed to fetch')
  })

  it('zeigt bei einem gescheiterten Umzug den Katalogtext statt des Servertexts', async () => {
    stubApi({ '/migration/confirm': { status: 500, body: 'Internal Server Error' } })

    const { phase, error, confirm } = useMigration()
    await confirm()

    expect(phase.value).toBe('pending')
    expect(error.value).toBe(translate('migration.confirmFailed'))
    expect(error.value).not.toContain('Internal Server Error')
  })
})
