// Browser-Gesamtprüfung von StockInfo — Werkzeug für die Agenten, kein
// Make-Target (Mike, 2026-10-02: Einem Lauf kann kein Mensch folgen).
//
// Startet eine eigene Instanz mit temporärer Datenbank und den Offline-Daten
// aus `examples/`, klickt die Hauptwege in Chrome durch und prüft Inhalte,
// nicht Pixel. Jeder Weg nennt die Konsolen- und HTTP-Fehler, die er
// erwartet; jeder andere lässt ihn scheitern. Die Arbeitsdatenbank `data/`
// wird nie berührt, ins Netz geht keine Anfrage.
//
// Aufruf aus `dashboard/` (Node 26+):
//
//   node e2e/visual-check.mjs               # alle Wege, sichtbares Chrome
//   HEADLESS=1 node e2e/visual-check.mjs    # ohne Fenster
//   ONLY=W2,W5 node e2e/visual-check.mjs    # nur diese Wege (Nummern wie im Bericht)
//   ONLINE=1 node e2e/visual-check.mjs      # dazu W18: ein Papier über die echten Quellen
//   CHROME=<Pfad> node e2e/visual-check.mjs # Chrome an anderem Ort
//
// W17 „Arbeitsbestand“ läuft nur mit `DB_COPY` und `EXPECTED` und wird von
// `scripts/compare_database_versions.py` gestartet (T-97), nicht von Hand.
//
// Ergebnis: eine Zeile `OK`/`FAIL` je Weg, `report.md` und Screenshots unter
// `.tmp/visual-check/<Zeitstempel>/`. Exit-Code 0 nur, wenn alle Wege grün sind.
import { spawn, spawnSync } from 'node:child_process'
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { createServer as createHttpServer } from 'node:http'
import { createServer } from 'node:net'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { DatabaseSync } from 'node:sqlite'
import { fileURLToPath } from 'node:url'

import { chromium } from 'playwright-core'

import { formatPrice } from '../src/utils/numberFormat.ts'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..')
const STAMP = new Date().toISOString().replace(/[:.]/g, '-')
// `VISUAL_OUT` setzt `scripts/compare_database_versions.py` für W17: Bilder
// echter Daten liegen dann in dessen Laufordner und werden mit ihm gelöscht.
const OUT = process.env.VISUAL_OUT ?? join(ROOT, '.tmp', 'visual-check', STAMP)
const CHROME = process.env.CHROME ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const ONLY = process.env.ONLY ? new Set(process.env.ONLY.split(',')) : null
const HEADLESS = process.env.HEADLESS === '1'
// W17 ist ein sichtbarer Pflichtweg (T-97): ohne Fenster kein Lauf, und das
// vor dem Start von Server und Chrome.
if (process.env.DB_COPY && HEADLESS) {
  console.log('FAIL W17 Arbeitsbestand — W17 braucht ein sichtbares Fenster, HEADLESS=1 ist nicht erlaubt')
  process.exit(1)
}
const WINDOW_X = 100
const VIEWPORT = { width: 1512, height: 860 }
// Die fremde Webseite in W23; Chrome löst den Namen auf 127.0.0.1 auf.
const FOREIGN_HOST = 'evil.example'

class CheckFailed extends Error {}

/** Bricht den laufenden Weg mit einer lesbaren Begründung ab. */
function check(condition, message) {
  if (!condition) throw new CheckFailed(message)
}

/**
 * Liegt das Fenster auf dem Hauptmonitor?
 *
 * Unter macOS beginnt nur der Hauptmonitor bei x = 0 mit der Menüleiste
 * oben; ein Monitor daneben, darüber oder darunter hat einen anderen
 * Ursprung. Chrome meldet den Monitor des Fensters über `screen`.
 */
async function checkOnMainDisplay(page) {
  const place = await page.evaluate(() => ({ left: screen.availLeft, top: screen.availTop, x: window.screenX, width: screen.width }))
  check(place.left === 0 && place.top >= 0 && place.top < 100 && place.x >= 0 && place.x < place.width,
    `Fenster nicht auf dem Hauptmonitor: ${JSON.stringify(place)}`)
  check(place.x >= WINDOW_X, `Fenster liegt unter dem Dock: x = ${place.x} statt mindestens ${WINDOW_X}`)
}

// ─── Instanz ──────────────────────────────────────────────────────────────

function freePort() {
  return new Promise((done) => {
    const server = createServer()
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address()
      server.close(() => done(port))
    })
  })
}

/** Ein frisches Datenverzeichnis mit Offline-Profil — nie das Projekt-`data/`. */
function offlineDataDir() {
  const directory = mkdtempSync(join(tmpdir(), 'stockinfo-visual-'))
  check(!resolve(directory).startsWith(join(ROOT, 'data')), `${directory} liegt im Projekt-data/`)
  const assets = join(directory, 'assets-standalone.yaml')
  cpSync(join(ROOT, 'examples', 'assets-standalone.yaml'), assets)
  const sources = readFileSync(join(ROOT, 'examples', 'sources-standalone.yaml'), 'utf8')
  check(sources.includes('/data/assets-standalone.yaml'), 'Quellenvorlage nennt den erwarteten Pfad nicht mehr')
  // `replaceAll`: Der Pfad steht auch im Kommentarkopf der Vorlage.
  writeFileSync(join(directory, 'sources.yaml'), sources.replaceAll('/data/assets-standalone.yaml', assets))
  return directory
}

/** Baut das Dashboard einmal in den Ausgabeordner. */
function buildDashboard() {
  const dist = join(OUT, 'dist')
  const result = spawnSync('npx', ['vite', 'build', '--outDir', dist, '--emptyOutDir'], {
    cwd: join(ROOT, 'dashboard'),
    stdio: 'inherit',
  })
  check(result.status === 0, 'Dashboard-Build gescheitert')
  // Wie docker/build.sh und das Dockerfile: Das Quellarchiv liegt neben dem Dashboard.
  const archive = spawnSync('git', ['archive', '--format=tgz', '--prefix=stockinfo/', '-o', join(dist, 'stockinfo-source.tgz'), 'HEAD'], { cwd: ROOT, stdio: 'inherit' })
  check(archive.status === 0, 'Quellarchiv nicht erzeugt')
  return dist
}

/**
 * Startet `uvicorn` auf eigenem Port; nur dieser Prozess wird später beendet.
 * `port` nur für einen Neustart unter derselben Adresse (W19).
 *
 * Wartet auf `/health`, nicht auf `/ready`: Mit ausstehendem Umzug bleibt
 * `/ready` absichtlich `503`, und genau diesen Zustand prüft der
 * Migrationsweg.
 */
async function startServer(dataDir, dist, port = null) {
  port ??= await freePort()
  const log = join(OUT, `server-${port}.log`)
  const child = spawn(join(ROOT, '.venv', 'bin', 'uvicorn'), ['app.main:app', '--host', '127.0.0.1', '--port', String(port)], {
    cwd: ROOT,
    env: { ...process.env, DATABASE_PATH: join(dataDir, 'stockinfo.db'), STATIC_DIR: dist },
    stdio: ['ignore', 'pipe', 'pipe'],
  })
  const lines = []
  child.stdout.on('data', (chunk) => lines.push(String(chunk)))
  child.stderr.on('data', (chunk) => lines.push(String(chunk)))
  child.on('exit', () => writeFileSync(log, lines.join('')))
  const base = `http://127.0.0.1:${port}`
  for (let attempt = 0; attempt < 60; attempt += 1) {
    try {
      if ((await fetch(`${base}/health`)).ok) return { base, child, lines }
    } catch {
      // Server startet noch.
    }
    await new Promise((done) => setTimeout(done, 500))
  }
  child.kill('SIGTERM')
  throw new CheckFailed(`Server auf ${port} kam nicht hoch`)
}

/**
 * Beendet den Server; ein zweiter Aufruf für denselben Server kehrt sofort zurück.
 *
 * Ein per Signal beendeter Prozess hat keinen `exitCode`, sondern einen
 * `signalCode`. Nur `exitCode` zu prüfen ließ einen zweiten Aufruf auf ein
 * `exit` warten, das nie mehr kommt (gemessen in W17).
 */
function stopServer(server) {
  return new Promise((done) => {
    if (server.child.exitCode !== null || server.child.signalCode !== null) return done()
    server.child.once('exit', () => done())
    server.child.kill('SIGTERM')
  })
}

/** Zählt in der Datenbank der Instanz — nur lesend. */
function readOnlyCount(dataDir, sql) {
  const database = new DatabaseSync(join(dataDir, 'stockinfo.db'), { readOnly: true })
  try {
    return Number(database.prepare(sql).get().n)
  } finally {
    database.close()
  }
}

async function api(server, path, options = {}) {
  const response = await fetch(server.base + path, options)
  const body = response.headers.get('content-type')?.includes('json') ? await response.json() : await response.text()
  return { status: response.status, body }
}

// ─── Wege ─────────────────────────────────────────────────────────────────

const results = []

/**
 * Führt einen Weg aus und wertet erwartete und unerwartete Fehler aus.
 *
 * `expect.http`: Liste von `{ status, url }` (Teilstring) — muss jeweils
 * mindestens einmal kommen. `expect.console`: Liste regulärer Ausdrücke für
 * Konsolenfehler, die kommen müssen. Alles andere ab 400 und jeder andere
 * Konsolenfehler lässt den Weg scheitern.
 */
async function way(id, title, expect, body) {
  if (ONLY && !ONLY.has(id)) return
  const httpErrors = []
  const consoleErrors = []
  const externalRequests = []
  const pageErrors = []
  const contexts = []
  // Jeder Kontext meldet seine Fehler in dieselben Listen; Sprache und
  // Fensterbreite lassen sich je Seite wählen (W15, W16).
  const newContext = async ({ locale = 'en-US', viewport = VIEWPORT, hasTouch = false } = {}) => {
    const created = await browser.newContext({ viewport, colorScheme: 'dark', locale, hasTouch })
    // Ohne Netz zugesagt: Jede Anfrage an etwas anderes als diesen Rechner ist ein Fehler.
    created.on('request', (request) => {
      const url = request.url()
      const local = ['127.0.0.1', FOREIGN_HOST].some((host) => url.startsWith(`http://${host}:`))
      if (/^https?:/.test(url) && !local) externalRequests.push(url)
    })
    created.on('response', (response) => {
      if (response.status() >= 400) httpErrors.push({ status: response.status(), url: response.url() })
    })
    created.on('console', (message) => {
      if (message.type() === 'error') consoleErrors.push(message.text())
    })
    // Eine unbehandelte Ausnahme der Seite ist kein Konsolenereignis — ohne
    // diesen Zweig bliebe eine abgestürzte Funktion unsichtbar.
    created.on('weberror', (failure) => pageErrors.push(String(failure.error()?.message ?? failure.error())))
    contexts.push(created)
    return created
  }
  const context = await newContext()
  const shots = []
  const ctx = {
    context,
    browserContext: newContext,
    async page(path = '/', options = null) {
      const page = await (options ? await newContext(options) : context).newPage()
      await page.goto(state.server.base + path)
      await settle(page)
      if (!HEADLESS) await checkOnMainDisplay(page)
      return page
    },
    // `hovered`: Der Zeiger bleibt auf diesem Element, etwa für einen Tooltip;
    // `position` ist die Stelle darin, ohne Angabe die Mitte.
    async shot(page, name, hovered = null, position = undefined) {
      if (hovered) await hovered.hover({ position })
      else await page.mouse.move(2, 2)
      await page.waitForTimeout(250)
      const file = `${id}-${name}.png`
      await page.screenshot({ path: join(OUT, file), fullPage: false })
      shots.push(file)
    },
  }
  const started = Date.now()
  let failure = null
  try {
    await body(ctx)
    const wantedHttp = expect.http ?? []
    const wantedConsole = expect.console ?? []
    for (const wanted of wantedHttp) {
      check(httpErrors.some((seen) => seen.status === wanted.status && seen.url.includes(wanted.url)),
        `erwartete Antwort ${wanted.status} auf ${wanted.url} kam nicht`)
    }
    for (const pattern of wantedConsole) {
      check(consoleErrors.some((text) => pattern.test(text)), `erwarteter Konsolenfehler ${pattern} kam nicht`)
    }
    const unexpectedHttp = httpErrors.filter((seen) => !wantedHttp.some(
      (wanted) => seen.status === wanted.status && seen.url.includes(wanted.url)))
    check(unexpectedHttp.length === 0, `unerwartete Antworten: ${JSON.stringify(unexpectedHttp)}`)
    const unexpectedConsole = consoleErrors.filter((text) => !wantedConsole.some((pattern) => pattern.test(text))
      // Der Browser meldet jede Antwort ab 400 zusätzlich als Konsolenfehler;
      // die HTTP-Prüfung oben hat sie schon eingeordnet.
      && !/Failed to load resource: the server responded with a status of/.test(text))
    check(unexpectedConsole.length === 0, `unerwartete Konsolenfehler: ${JSON.stringify(unexpectedConsole)}`)
    check(pageErrors.length === 0, `unbehandelte Seitenfehler: ${JSON.stringify(pageErrors)}`)
    check(externalRequests.length === 0, `Anfragen ins Netz: ${JSON.stringify([...new Set(externalRequests)].slice(0, 5))}`)
  } catch (error) {
    // Bei Playwright-Fehlern die Zeile mit dem gesuchten Element mitnehmen —
    // die erste Zeile sagt nur „Timeout“.
    const lines = String(error.message).split('\n')
    const target = lines.find((line) => line.includes('waiting for'))?.trim()
    failure = error instanceof CheckFailed ? error.message : `${error.name}: ${lines[0]}${target ? ` (${target})` : ''}`
    // Was im Moment des Scheiterns zu sehen war — sonst bleibt nur der Text.
    for (const [index, open] of contexts.flatMap((each) => each.pages()).entries()) {
      const file = `${id}-failure-${index + 1}.png`
      await open.screenshot({ path: join(OUT, file) }).then(() => shots.push(file), () => {})
    }
  } finally {
    for (const each of contexts) await each.close()
  }
  const seconds = ((Date.now() - started) / 1000).toFixed(1)
  results.push({ id, title, ok: !failure, failure, seconds, shots })
  console.log(`${failure ? 'FAIL' : 'OK  '} ${id} ${title} (${seconds} s)${failure ? ` — ${failure}` : ''}`)
}

async function settle(page) {
  await page.waitForLoadState('networkidle')
  await page.waitForTimeout(600)
}

function row(page, text) {
  return page.locator('.instrument-row', { hasText: text }).first()
}

/** Wechselt im offenen Detailbereich auf den Reiter `name`. */
async function openTab(page, name) {
  await settle(page)
  await page.getByRole('tab', { name, exact: true }).click()
  await settle(page)
}

/** Dasselbe am Handy: Dort steht statt der Reiter eine Auswahlliste. */
async function pickSection(page, card, name) {
  await settle(page)
  await card.locator('.ux-settings-tabs__select .n-base-selection').click()
  await page.locator('.n-base-select-option', { hasText: name }).click()
  await settle(page)
}

/** Der Knopf im Kopf einer Gruppe der Übersicht. */
function groupHeader(page, label) {
  return page.locator('.group-header', { hasText: label })
}

/**
 * Ergänzt die Antwort von `/instruments` um Papiere, die der Offline-Bestand
 * nicht hergibt: ein zweites derselben Gattung und eines ohne Gattung.
 */
async function addInstrumentCopies(context, copies) {
  await context.route((url) => url.pathname === '/instruments', async (route) => {
    if (route.request().method() !== 'GET') return route.fallback()
    const response = await route.fetch()
    const items = await response.json()
    const added = copies.map(({ from, ...changes }) => (
      { ...items.find((item) => item.symbol === from), ...changes }))
    await route.fulfill({ response, json: [...items, ...added] })
  })
}

/** Der gerade offene Hinweis. */
function openHint(page) {
  return page.locator('.n-tooltip:visible')
}

/** Ein versehentliches Enter soll eine Rückfrage abbrechen, nicht bestätigen. */
async function checkCancelFocused(dialog) {
  await dialog.waitFor()
  // Der Fokus wandert erst nach der Einblendung auf den Knopf.
  await dialog.page().waitForTimeout(600)
  const focused = await dialog.getByRole('button', { name: 'Cancel' })
    .evaluate((button) => button === document.activeElement)
  check(focused, 'Rückfrage: Der Fokus liegt nicht auf „Cancel“')
}

/** Enter auf „Cancel“, Escape und ein Klick daneben schließen die Rückfrage, jedes für sich. */
async function checkCancellations(dialog, open) {
  const page = dialog.page()
  const cancellations = {
    Enter: () => page.keyboard.press('Enter'),
    Escape: () => page.keyboard.press('Escape'),
    'Klick daneben': () => page.mouse.click(5, 400),
  }
  for (const [name, cancel] of Object.entries(cancellations)) {
    await open()
    await checkCancelFocused(dialog)
    await cancel()
    await dialog.waitFor({ state: 'hidden', timeout: 3000 }).catch(() => check(false, `${name} schließt die Rückfrage nicht`))
  }
}

/**
 * Der Balken steht unter dem aktiven Reiter, „About“ rechts abgesetzt.
 *
 * Gemessen statt angesehen: Naive misst den Balken nicht nach, wenn sich nur
 * die Beschriftungen ändern — nach einem Sprachwechsel stand er daneben.
 */
async function checkSettingsTabs(page, when) {
  const place = await page.locator('.ux-settings-tabs').evaluate((root) => {
    const edges = (element) => {
      const { left, right } = element.getBoundingClientRect()
      return { left: Math.round(left), right: Math.round(right) }
    }
    const all = [...root.querySelectorAll('.n-tabs-tab')].map(edges)
    return {
      bar: edges(root.querySelector('.n-tabs-bar')),
      active: edges(root.querySelector('.n-tabs-tab--active')),
      gaps: all.slice(1).map((tab, index) => tab.left - all[index].right),
    }
  })
  check(Math.abs(place.bar.left - place.active.left) <= 1 && Math.abs(place.bar.right - place.active.right) <= 1,
    `${when}: Balken nicht unter dem aktiven Reiter: ${JSON.stringify(place)}`)
  check(place.gaps.at(-1) > 3 * Math.max(...place.gaps.slice(0, -1)), `${when}: „About“ steht nicht abgesetzt: ${place.gaps}`)
}

/**
 * Der Tastaturrahmen des fokussierten Reiters: an allen vier Seiten zu sehen,
 * frei von der Beschriftung.
 *
 * Gemessen am Bild mit und ohne Fokus. Stile allein sagen nicht, ob die
 * Reiterleiste oder ein Behälter der App den Rahmen abschneidet.
 */
async function checkTabFocusRing(page, name) {
  const tab = page.getByRole('tab', { name })
  const margin = 12
  const box = await tab.boundingBox()
  const clip = {
    x: Math.floor(box.x) - margin,
    y: Math.floor(box.y) - margin,
    width: Math.ceil(box.width) + 2 * margin,
    height: Math.ceil(box.height) + 2 * margin,
  }
  const label = await tab.evaluate((element) => {
    const range = document.createRange()
    range.selectNodeContents(element)
    const { left, top, right, bottom } = range.getBoundingClientRect()
    return { left, top, right, bottom }
  })
  const focused = await page.screenshot({ clip, animations: 'disabled' })
  await tab.evaluate((element) => element.blur())
  const plain = await page.screenshot({ clip, animations: 'disabled' })
  await tab.focus()
  const ring = await page.evaluate(async ({ images, clip, label }) => {
    const [before, after] = await Promise.all(images.map(async (source) => {
      const image = new Image()
      image.src = `data:image/png;base64,${source}`
      await image.decode()
      const canvas = document.createElement('canvas')
      canvas.width = clip.width
      canvas.height = clip.height
      const drawing = canvas.getContext('2d')
      drawing.drawImage(image, 0, 0, clip.width, clip.height)
      return drawing.getImageData(0, 0, clip.width, clip.height).data
    }))
    const inner = { left: label.left - clip.x, right: label.right - clip.x, top: label.top - clip.y, bottom: label.bottom - clip.y }
    // Je Seite die längste geänderte Linie: Zeilen über/unter, Spalten neben der Beschriftung.
    const rows = new Array(clip.height).fill(0)
    const columns = new Array(clip.width).fill(0)
    let onLabel = 0
    for (let y = 0; y < clip.height; y += 1) {
      for (let x = 0; x < clip.width; x += 1) {
        const at = 4 * (y * clip.width + x)
        if (![0, 1, 2].some((channel) => Math.abs(before[at + channel] - after[at + channel]) > 24)) continue
        const beside = x + 1 <= inner.left || x >= inner.right
        const aboveOrBelow = y + 1 <= inner.top || y >= inner.bottom
        if (!beside && !aboveOrBelow) onLabel += 1
        if (!beside) rows[y] += 1
        if (!aboveOrBelow) columns[x] += 1
      }
    }
    const width = inner.right - inner.left
    const height = inner.bottom - inner.top
    return {
      onLabel,
      top: Math.max(...rows.slice(0, Math.floor(inner.top))) / width,
      bottom: Math.max(...rows.slice(Math.ceil(inner.bottom))) / width,
      left: Math.max(...columns.slice(0, Math.floor(inner.left))) / height,
      right: Math.max(...columns.slice(Math.ceil(inner.right))) / height,
    }
  }, { images: [plain.toString('base64'), focused.toString('base64')], clip, label })
  check(ring.onLabel === 0, `Tastaturrahmen von „${name}“ liegt auf der Beschriftung: ${JSON.stringify(ring)}`)
  for (const side of ['top', 'right', 'bottom', 'left']) {
    check(ring[side] > 0.9, `Tastaturrahmen von „${name}“ fehlt an der Seite ${side}: ${JSON.stringify(ring)}`)
  }
}

/** Drückt `key` auf dem Reiter mit Fokus: Reiter `index` ist danach gewählt und hat den Fokus samt Rahmen. */
async function checkTabKey(page, key, index) {
  await page.keyboard.press(key)
  await settle(page)
  const tab = page.getByRole('tab').nth(index)
  const name = await tab.innerText()
  const reached = await tab.evaluate((element) => ({
    selected: element.getAttribute('aria-selected') === 'true',
    focused: element === document.activeElement,
  }))
  check(reached.selected && reached.focused, `Taste ${key} führt nicht auf den Reiter „${name}“: ${JSON.stringify(reached)}`)
  await checkTabFocusRing(page, name)
}

/**
 * Hinweise am Handy: Antippen zeigt die Erklärung.
 *
 * Mausklick und Antippen sind absichtlich gemischt: Mit ux-foundation 0.14.0
 * blieb das (i) nach einem Mausklick auf die Karte beim Antippen zu.
 */
async function checkHintsOnTap(ctx, options) {
  let page = await ctx.page('/#/settings?tab=environment', options)
  const address = page.url()
  await page.locator('.ux-hint__trigger').tap()
  await page.waitForTimeout(500)
  check(page.url() === address, `Antippen des Hinweises verlässt die Seite: ${page.url()}`)
  check((await openHint(page).allInnerTexts()).join().includes('default exchange'), 'Antippen zeigt die Erklärung zu „Strict exchange“ nicht')
  await ctx.shot(page, 'tap-environment')
  await openHint(page).getByRole('link').tap()
  await settle(page)
  check(page.url().endsWith('#/exchanges'), `Verweis im Hinweis führt nicht zur Börsentabelle: ${page.url()}`)
  check(await page.locator('.exchanges').isVisible(), 'Börsentabelle ist nach dem Verweis nicht zu sehen')
  await page.context().close()

  page = await ctx.page('/#/assets', options)
  await page.getByRole('button', { name: /more/ }).first().click()
  await pickSection(page, page.locator('.icard').first(), 'Details')
  await page.locator('.drilldown .ux-hint__trigger--info').tap()
  await page.waitForTimeout(500)
  check(await openHint(page).count() === 1, 'Antippen des (i) öffnet den Hinweis nach einem Mausklick auf die Karte nicht')
  await ctx.shot(page, 'tap-info')
  await page.context().close()
}

async function checkNoSidewaysScroll(page, when) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  check(overflow <= 1, `${when}: ${overflow} px waagerecht zu breit`)
}

/** Öffnet jeden sichtbaren Hinweis der Seite: ganz im Bild, und die Seite rollt nicht zur Seite. */
async function checkHintsInView(ctx, page, when) {
  const triggers = page.locator('.ux-hint__trigger:visible')
  const count = await triggers.count()
  check(count > 0, `${when}: kein Hinweis zu sehen`)
  const { width, height } = page.viewportSize()
  for (let index = 0; index < count; index += 1) {
    const trigger = triggers.nth(index)
    await trigger.scrollIntoViewIfNeeded()
    await trigger.hover()
    const hint = page.locator('.n-tooltip:visible')
    await hint.waitFor({ timeout: 3000 })
    // Die Einblendung vergrößert den Hinweis; erst danach stimmt das Maß.
    await page.waitForTimeout(400)
    const place = await hint.boundingBox()
    await ctx.shot(page, `${when}-hint-${index + 1}`, trigger)
    check(place.x >= 0 && place.x + place.width <= width && place.y >= 0 && place.y + place.height <= height,
      `${when}: Hinweis ${index + 1} ragt aus dem Bild: ${JSON.stringify(place)}`)
    await checkNoSidewaysScroll(page, `${when}, Hinweis ${index + 1} offen`)
    await page.mouse.move(2, 2)
    await hint.waitFor({ state: 'hidden', timeout: 3000 })
  }
}

/**
 * Misst die Bildpunkte des Diagramms in der Akzentfarbe des gesetzten Themes.
 *
 * `count` ist ihre Zahl. `endHeights` sind die Höhen der Farbe in CSS-Pixeln,
 * 1, 4 und 7 px links vom rechten Ende: Ein ganzer Punkt mit 4 px Radius ist
 * in der Mitte am höchsten, ein am Rand abgeschnittener ganz rechts.
 */
function accentPixels(chart) {
  return chart.evaluate((canvas) => {
    const accent = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim().split(/\s+/).map(Number)
    const { data } = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height)
    const columns = new Map()
    let count = 0
    for (let at = 0; at < data.length; at += 4) {
      if (data[at + 3] === 255 && accent.every((value, channel) => Math.abs(data[at + channel] - value) < 6)) {
        count += 1
        const column = (at / 4) % canvas.width
        columns.set(column, (columns.get(column) ?? 0) + 1)
      }
    }
    const scale = canvas.width / canvas.clientWidth
    const end = Math.max(...columns.keys())
    const endHeights = [1, 4, 7].map((offset) => (columns.get(end - Math.round(offset * scale)) ?? 0) / scale)
    return { count, endHeights }
  })
}

/** Der letzte Kurs ist als ganzer Punkt markiert, nicht nur als Linienende. */
async function checkEndMark(chart, when) {
  const { endHeights } = await accentPixels(chart)
  const [right, middle, left] = endHeights
  check(middle >= 7 && middle > right && middle > left,
    `${when}: letzter Kurs ist nicht als ganzer Punkt markiert (Höhen ${endHeights.join(' / ')} px)`)
}

/** Derselbe Schlüssel wie `instrument_key` in `scripts/compare_database_versions.py`. */
function instrumentKey(item) {
  const identity = item.identity ?? {}
  return identity.isin || ['ticker', 'mic', 'base', 'quote_currency'].map((field) => identity[field] ?? 'None').join('/')
}

/** JSON mit sortierten Schlüsseln — Gleichheit unabhängig von der Feldreihenfolge. */
function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(',')}}`
  }
  return JSON.stringify(value)
}

/**
 * W17: Jedes erwartete Papier in API und Oberfläche.
 *
 * API: das ganze Papier gleich der Antwort des alten Stands — Kurs, Details,
 * manuelle Werte. Oberfläche: je Zeile Name und Kurs in der Schreibweise der App,
 * bei Papieren mit Textdetails die Werte im aufgeklappten Detailbereich.
 */
async function checkStoredAssets(ctx, expected, round) {
  const current = (await api(state.server, '/instruments')).body
  check(current.length === Object.keys(expected).length,
    `${round}: ${current.length} statt ${Object.keys(expected).length} Papiere`)
  const byKey = Object.fromEntries(current.map((item) => [instrumentKey(item), item]))
  // Eigener Kontext je Runde: Offene Verbindungen des gemeinsamen Kontexts
  // hielten den Server beim Stopp fest (gemessen: `stopServer` hing).
  const page = await ctx.page('/', {})
  // Hier zählen die gespeicherten Details; ob die Offline-Quellen zu jedem
  // Papier eine Kursreihe hergeben, ist nicht Gegenstand der Prüfung.
  await page.route('**/daily?*', (route) => route.fulfill({ json: [] }))
  let detailsChecked = 0
  for (const [key, old] of Object.entries(expected)) {
    check(byKey[key] && canonical(byKey[key]) === canonical(old), `${round}: ${old.symbol} weicht von der Antwort vor der Umstellung ab`)
    const line = row(page, old.identity?.isin ?? old.symbol)
    // Der Browser fasst Leerzeichenfolgen zusammen; gespeicherte Namen
    // enthalten solche Folgen (gemessen im Arbeitsbestand).
    const text = (await line.innerText()).replace(/\s+/g, ' ')
    const name = old.name.replace(/\s+/g, ' ')
    const shown = old.latest_price === null ? '-'
      : formatPrice(old.latest_price, 'en-US')
    check(text.includes(name) && text.includes(shown), `${round}: Zeile ${old.symbol} zeigt nicht „${name}“ und ${shown}`)
    const texts = Object.values(old.details ?? {}).map((detail) => detail.value).filter((value) => typeof value === 'string')
    if (texts.length === 0) continue
    await line.locator('td.caret-col button').click()
    await openTab(page, 'Details')
    const detail = await page.locator('.drilldown').first().innerText()
    for (const value of texts) check(detail.includes(value), `${round}: ${old.symbol} zeigt Detail „${value}“ nicht`)
    detailsChecked += 1
    await line.locator('td.caret-col button').click()
    await settle(page)
  }
  check(detailsChecked >= 3, `${round}: nur ${detailsChecked} Papiere mit Details geprüft`)
  await ctx.shot(page, round.toLowerCase())
  await page.context().close()
}

/** Das Papier aus `GET /instruments` — per Symbol oder ISIN (steht in `identity`). */
async function paper(key) {
  const list = (await api(state.server, '/instruments')).body
  return list.find((item) => item.symbol === key || item.identity?.isin === key)
}

// Die Papiere der Offline-Vorlage, mit der Eingabe, über die sie aufgenommen
// werden, und dem Kurs aus der Datei (Anleihe und Index: letzter Schlusskurs).
const PAPERS = [
  { input: 'IE00B4L5Y983', symbol: 'EUNL.DE', kind: 'listed', type: 'etf', price: 128.21, shown: '128.21' },
  { input: 'US0378331005', symbol: 'APC.DE', kind: 'listed', type: 'stock', price: 277.4, shown: '277.40' },
  { input: 'BTC-EUR', symbol: 'BTC-EUR', kind: 'pair', type: 'crypto', price: 94500, shown: '94,500.00' },
  { input: 'DE0001102531', symbol: 'DE0001102531', kind: 'isin_only', type: 'bond', price: 99.42, shown: '99.42' },
  { input: 'DE0009848119', symbol: 'DE0009848119', kind: 'isin_only', type: 'fund', price: 142.5, shown: '142.50' },
  { input: '^990100-USD-STRD', symbol: '^990100-USD-STRD', kind: 'index', type: 'index', price: 1010, shown: '1,010.00' },
]

// ─── Ablauf ───────────────────────────────────────────────────────────────

mkdirSync(OUT, { recursive: true })
console.log(`Ausgabe: ${OUT}`)
const dist = buildDashboard()
const state = { dataDir: offlineDataDir(), server: null }
state.server = await startServer(state.dataDir, dist)
// Erst im geschützten Bereich starten: Scheitert Chrome, muss der eigene
// Server trotzdem beendet und der Bericht geschrieben werden.
let browser = null

try {
  browser = await chromium.launch({
    executablePath: CHROME,
    headless: HEADLESS,
    // Sichtbare Läufe auf dem Hauptmonitor (Mike, 2026-10-02): Unter macOS
    // liegt dessen Ursprung bei (0,0); 100 px Abstand links lassen das Dock
    // frei. `ctx.page` prüft die Lage je Seite.
    // Der fremde Hostname aus W23 zeigt auf diesen Rechner, nicht ins Netz.
    args: ['--no-first-run', `--host-resolver-rules=MAP ${FOREIGN_HOST} 127.0.0.1`, ...(HEADLESS ? [] : [`--window-position=${WINDOW_X},0`])],
  })

  await way('W1', 'Start', {}, async (ctx) => {
    check((await api(state.server, '/health')).status === 200, '/health nicht 200')
    check((await api(state.server, '/ready')).status === 200, '/ready nicht 200')
    const page = await ctx.page('/')
    check(await page.locator('.instrument-row').count() === 0, 'Übersicht ist nicht leer')
    await ctx.shot(page, 'empty')
  })

  await way('W2', 'Aufnahme', {
    http: [{ status: 400, url: '/instruments/intake' }],
    console: [/intake|add/i],
  }, async (ctx) => {
    const page = await ctx.page('/')
    const input = page.getByPlaceholder('ISIN or symbol')
    // Das Kürzel eines Index errät niemand: Der Hinweis am Feld nennt es,
    // auch ohne Maus.
    await input.focus()
    await page.keyboard.press('Tab')
    await page.waitForTimeout(500)
    const hint = (await openHint(page).allInnerTexts()).join()
    for (const example of ['IE00B3RBWM25', 'VGWL.DE', 'BTC-EUR', '^990100-USD-STRD', '^892400-USD-STRD']) {
      check(hint.includes(example), `Eingabehinweis nennt ${example} nicht: ${hint}`)
    }
    await ctx.shot(page, 'input-hint')
    await page.keyboard.press('Escape')
    for (const paper of PAPERS) {
      await input.fill(paper.input)
      await page.getByRole('button', { name: 'Add', exact: true }).click()
      await page.waitForTimeout(1200)
      await settle(page)
      check(await row(page, paper.symbol).count() === 1, `${paper.input}: keine Zeile ${paper.symbol}`)
    }
    const listed = (await api(state.server, '/instruments')).body
    for (const paper of PAPERS) {
      const stored = listed.find((item) => item.symbol === paper.symbol)
      check(stored?.identity.kind === paper.kind, `${paper.symbol}: Form ${stored?.identity.kind} statt ${paper.kind}`)
      check(stored?.type === paper.type, `${paper.symbol}: Gattung ${stored?.type} statt ${paper.type}`)
      check(stored?.latest_price === paper.price, `${paper.symbol}: Kurs ${stored?.latest_price} statt ${paper.price}`)
      check((await row(page, paper.symbol).innerText()).includes(paper.shown), `${paper.symbol}: Zeile zeigt nicht ${paper.shown}`)
    }
    await ctx.shot(page, 'all-added')
    // Zwei Fehlversuche: ein unbekanntes Papier und eine verschriebene ISIN.
    // Letztere muss als ISIN-Fehler erscheinen, nicht als Symbol ohne
    // Börsenzusatz (T-95). Die Symbolmeldung darf nirgends stehen.
    const failures = [
      ['XX0000000000', 'None of the configured sources found a security for XX0000000000', 'unknown'],
      ['DE000110253X', 'DE000110253X is not shaped like an ISIN.', 'malformed'],
    ]
    for (const [value, expected, name] of failures) {
      await input.fill(value)
      await page.getByRole('button', { name: 'Add', exact: true }).click()
      await page.waitForTimeout(1500)
      const shown = await page.locator('body').innerText()
      check(shown.includes(expected), `${value}: keine verständliche Meldung („${expected}“)`)
      check(!shown.includes('exchange suffix'), `${value}: Meldung spricht von einem Börsenzusatz`)
      await ctx.shot(page, name)
      const toasts = page.locator('.n-notification')
      check(await toasts.getByRole('button', { name: 'Close message', exact: true }).count() === await toasts.count(),
        '✕ der Meldung heißt auf Englisch nicht „Close message“')
      for (const close of await page.getByRole('button', { name: /close/i }).all()) await close.click().catch(() => {})
    }
    const german = await ctx.page('/', { locale: 'de-DE' })
    await german.getByPlaceholder('ISIN oder Symbol').fill('DE000110253X')
    await german.getByRole('button', { name: 'Hinzufügen', exact: true }).click()
    await german.locator('.n-notification').waitFor()
    const close = german.locator('.n-notification').getByRole('button', { name: 'Meldung schließen', exact: true })
    check(await close.count() === 1, '✕ der Meldung heißt auf Deutsch nicht „Meldung schließen“')
    await close.focus()
    await german.keyboard.press('Enter')
    await german.locator('.n-notification').waitFor({ state: 'detached', timeout: 3000 })
      .catch(() => check(false, 'Meldung schließt nicht über die Tastatur'))
    await german.context().close()
    check(await page.locator('.instrument-row').count() === PAPERS.length, 'Fehlversuch hat die Übersicht verändert')
    // Die Offline-Quelle kennt je Papier nur eine Börse; die Rückfrage dazu
    // kommt deshalb aus einer vorgegebenen Antwort, das Speichern verzögert.
    const suggestion = {
      status: 'confirmation_required', name: 'Vanguard', exchange: 'NYSE Arca', currency: 'CHF',
      identity: { kind: 'listed', ticker: 'VTI', mic: 'ARCX', isin: 'US9229087690' },
      preferred: { mic: 'XETR', name: 'Xetra', currency: 'EUR' },
    }
    const confirmed = []
    await page.route('**/instruments/intake', async (route) => {
      const listing = route.request().postDataJSON().confirmed_listing
      if (listing) {
        confirmed.push(listing)
        await new Promise((resolve) => setTimeout(resolve, 1500))
      }
      await route.fulfill({ json: suggestion })
    })
    await input.fill('vti.arcx')
    await page.getByRole('button', { name: 'Add', exact: true }).click()
    const question = page.getByRole('dialog', { name: 'Found on another exchange' })
    await checkCancelFocused(question)
    check((await question.innerText()).includes('I suggest NYSE Arca in CHF'), 'Rückfrage nennt die andere Börse nicht')
    await ctx.shot(page, 'other-exchange')
    await question.getByRole('button', { name: 'Accept' }).click()
    await page.keyboard.press('Escape')
    await page.mouse.click(5, 400)
    await page.waitForTimeout(600)
    check(await question.isVisible(), 'Rückfrage schließt, während gespeichert wird')
    check(await question.getByRole('button', { name: 'Cancel' }).isDisabled(), '„Cancel“ ist während des Speicherns frei')
    await page.waitForTimeout(1200)
    await page.keyboard.press('Escape')
    await question.waitFor({ state: 'hidden', timeout: 3000 }).catch(() => check(false, 'Escape schließt die Rückfrage nach dem Speichern nicht'))
    await page.waitForTimeout(300)
    await page.unroute('**/instruments/intake')
    check(JSON.stringify(confirmed) === JSON.stringify([suggestion.identity]),
      `bestätigt wurde nicht genau einmal das gezeigte Listing: ${JSON.stringify(confirmed)}`)
  })

  await way('W3', 'Übersicht', {}, async (ctx) => {
    const page = await ctx.page('/')
    check(await page.locator('.instrument-row').count() === PAPERS.length, `nicht ${PAPERS.length} Zeilen`)
    check((await page.locator('footer').innerText()).includes(`${PAPERS.length} instruments`), 'Fußzeile nennt die Anzahl nicht')
    // Sortiert wird je Gruppe; dafür braucht eine Gattung zwei Papiere.
    await addInstrumentCopies(ctx.context, [
      {
        from: 'EUNL.DE', symbol: 'AAA.DE', name: 'Second ETF', latest_price: 500, accumulating: true,
        details: { accumulating: {
          value: true, unit: null, currency: null, origin: 'provider', source: 'test', as_of: null,
          shadowed: false, manual_value: null, manual_currency: null,
        } },
      },
    ])
    await page.reload()
    await settle(page)
    const etfs = async () => (await page.locator('#assets-group-etf .instrument-row').allInnerTexts())
      .map((text) => text.trim().split(/\s+/)[0]).join(' ')
    // Links in den Kopf klicken: In der Mitte sitzt das Fragezeichen, das
    // absichtlich nicht sortiert.
    const header = page.locator('th.sortable', { hasText: 'Symbol' })
    await header.click({ position: { x: 6, y: 8 } })
    await settle(page)
    check(await header.getAttribute('aria-sort') === 'ascending', 'Symbolspalte nicht aufsteigend sortiert')
    const ascending = await etfs()
    await header.click({ position: { x: 6, y: 8 } })
    await settle(page)
    check(await header.getAttribute('aria-sort') === 'descending', 'Symbolspalte nicht absteigend sortiert')
    const descending = await etfs()
    check(ascending === 'AAA.DE EUNL.DE' && descending === 'EUNL.DE AAA.DE',
      `Reihenfolge nach Symbol stimmt nicht (auf ${ascending}, ab ${descending})`)
    // Eine zweite Spalte: Kurs absteigend — das teurere Papier vorn.
    const price = page.locator('th.sortable', { hasText: 'Price' })
    await price.click({ position: { x: 6, y: 8 } })
    await settle(page)
    if (await price.getAttribute('aria-sort') !== 'descending') {
      await price.click({ position: { x: 6, y: 8 } })
      await settle(page)
    }
    check(await price.getAttribute('aria-sort') === 'descending', 'Kursspalte nicht absteigend sortiert')
    check(await etfs() === 'AAA.DE EUNL.DE', `Reihenfolge nach Kurs stimmt nicht (${await etfs()})`)
    // „Ja" bei der Thesaurierung ist eine farbige Marke, kein bloßer Text.
    const badge = page.locator('#assets-group-etf .metric .badge').first()
    check(await badge.innerText() === 'Yes', `Thesaurierung nennt nicht „Yes", sondern „${await badge.innerText()}"`)
    const badgeColors = await badge.evaluate((node) => {
      const own = getComputedStyle(node)
      return { background: own.backgroundColor, text: own.color, inherited: getComputedStyle(node.closest('td')).color }
    })
    check(badgeColors.background !== 'rgba(0, 0, 0, 0)' && badgeColors.text !== badgeColors.inherited,
      `Marke der Thesaurierung ohne eigene Farbe: ${JSON.stringify(badgeColors)}`)
    await ctx.shot(page, 'sorted')
  })

  await way('W21', 'Gruppen nach Typ', {}, async (ctx) => {
    await addInstrumentCopies(ctx.context, [
      { from: 'EUNL.DE', symbol: 'AAA.DE', name: 'Second ETF' },
      { from: 'EUNL.DE', symbol: 'NOTYPE.DE', name: 'Paper without a type', type: '' },
    ])
    const page = await ctx.page('/')
    const labels = async (target) => (await target.locator('.group-header').allInnerTexts())
      .map((text) => text.replace(/\s+/g, ' ').trim().toLowerCase()).join(', ')
    const order = 'stocks 1, etfs 2, funds 1, bonds 1, crypto 1, indices 1, no type 1'
    check(await labels(page) === order, `Gruppen stimmen nicht: ${await labels(page)}`)
    await ctx.shot(page, 'open')

    // Kopf und Schild tragen dieselbe Farbe.
    for (const type of ['stock', 'etf', 'bond', 'fund']) {
      const [dot, badge] = await page.evaluate((name) => [
        getComputedStyle(document.querySelector(`.group-header.${name} .group-header__dot`)).backgroundColor,
        getComputedStyle(document.querySelector(`.badge.type.${name}`)).color,
      ], type)
      check(dot === badge, `${type}: Gruppenkopf ${dot}, Schild ${badge}`)
    }

    const visibleRows = page.locator('.instrument-row:visible')
    const all = PAPERS.length + 2
    await groupHeader(page, 'ETFs').click()
    check(await visibleRows.count() === all - 2, 'Klick auf den Gruppenkopf klappt nicht ein')
    check(await groupHeader(page, 'ETFs').getAttribute('aria-expanded') === 'false', 'eingeklappter Zustand fehlt für Hilfstechnik')
    await groupHeader(page, 'Stocks').focus()
    await page.keyboard.press('Enter')
    check(await visibleRows.count() === all - 3, 'Gruppe klappt nicht über die Tastatur ein')
    await ctx.shot(page, 'two-collapsed')

    await page.reload()
    await settle(page)
    check(await visibleRows.count() === all - 3, 'eingeklappte Gruppen sind nach dem Neuladen wieder offen')

    await page.getByRole('button', { name: 'Collapse all groups' }).click()
    check(await visibleRows.count() === 0, '„Collapse all groups“ lässt Zeilen stehen')
    await ctx.shot(page, 'all-collapsed')
    await page.getByRole('button', { name: 'Expand all groups' }).click()
    check(await visibleRows.count() === all, '„Expand all groups“ öffnet nicht alle Gruppen')

    // Nach Typ sortiert ordnen sich die Gruppen selbst; ohne Typ bleibt hinten.
    const typeColumn = page.locator('th.sortable', { hasText: 'Type' })
    await typeColumn.click({ position: { x: 6, y: 8 } })
    check(await labels(page) === 'bonds 1, crypto 1, etfs 2, funds 1, indices 1, stocks 1, no type 1',
      `nach Typ sortiert: ${await labels(page)}`)
    await typeColumn.click({ position: { x: 6, y: 8 } })
    await typeColumn.click({ position: { x: 6, y: 8 } })

    // Ein neues Papier in einer eingeklappten Gruppe muss zu sehen sein.
    await page.getByRole('button', { name: 'Collapse all groups' }).click()
    await ctx.context.unrouteAll()
    await addInstrumentCopies(ctx.context, [{ from: 'EUNL.DE', symbol: 'NEW.DE', name: 'New ETF' }])
    await page.route('**/instruments/intake', (route) => route.fulfill({
      json: { status: 'stored', name: 'New ETF', exchange: null, currency: 'EUR', identity: null, preferred: null },
    }))
    await page.getByPlaceholder(/ISIN or symbol/).fill('NEW.DE')
    await page.getByRole('button', { name: 'Add', exact: true }).click()
    await settle(page)
    check(await row(page, 'NEW.DE').isVisible(), 'neues Papier bleibt in der eingeklappten Gruppe verborgen')
    check(await groupHeader(page, 'Bonds').getAttribute('aria-expanded') === 'false', 'Aufnahme öffnet auch fremde Gruppen')

    // Schmal: dieselben Gruppen über den Karten, auch mit Finger-Knöpfen.
    const phone = await ctx.page('/', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true })
    check((await labels(phone)).startsWith('stocks 1, etfs 1'), `schmal stimmen die Gruppen nicht: ${await labels(phone)}`)
    await checkNoSidewaysScroll(phone, 'Gruppen schmal')
    const head = await phone.locator('.table__head').boundingBox()
    for (const name of ['Collapse all groups', 'Expand all groups']) {
      const box = await phone.getByRole('button', { name }).boundingBox()
      check(box.width >= 44 && box.height >= 44, `${name}: Fläche für Finger zu klein (${box.width} × ${box.height} px)`)
    }
    const header = await groupHeader(phone, 'Stocks').boundingBox()
    check(header.height >= 44, `Gruppenkopf für Finger zu niedrig (${header.height} px)`)
    await phone.locator('.tsort .n-base-selection').click()
    await phone.locator('.n-base-select-option', { hasText: 'Symbol' }).click()
    await settle(phone)
    const direction = await phone.locator('.tsort__dir').boundingBox()
    check(direction.x + direction.width <= head.x + head.width + 1, 'Sortierung ragt schmal aus der Kopfzeile')
    await phone.evaluate(() => window.scrollTo(0, 0))
    await ctx.shot(phone, 'narrow')
    await phone.getByRole('button', { name: 'Collapse all groups' }).click()
    check(await phone.locator('.icard:visible').count() === 0, 'schmal klappen nicht alle Gruppen ein')
    await ctx.shot(phone, 'narrow-collapsed')
  })

  // Nur die Anleihe hat in den Offline-Daten eine Kursreihe; bei den anderen
  // antwortet der Kursverlauf mit 404 und nennt den Grund an seiner Stelle.
  const noSeries = { status: 404, url: '/daily?period=' }
  const noSeriesLog = /useDaily\.load/

  await way('W4', 'Detailbereich', { http: [noSeries], console: [noSeriesLog] }, async (ctx) => {
    const page = await ctx.page('/')
    // Je Identitätsform die Werte aus `examples/assets-standalone.yaml`.
    // `fields` ist der ganze Feldteil, wörtlich: Bitcoin
    // hat in der Datei keine Kurshistorie, seine Volatilität fehlt also
    // ausdrücklich („-“). Der Fonds liefert nur den Anbieter; TER und Sitz
    // stehen leer, damit W6 sie von Hand eintragen kann.
    const expectations = {
      'EUNL.DE': { texts: ['iShares', 'Ireland', '0.2 %', 'yaml-file'] },
      'BTC-EUR': { fields: 'Volatility (1y)\n-' },
      '^990100-USD-STRD': { fields: 'Volatility (1y)\n-' },
      DE0001102531: { fields: 'No detail fields are declared for this instrument.' },
      DE0009848119: { texts: ['Source: yaml-file'], fields: 'Total expense ratio (TER)\n-\nFund provider\nDWS\nFund domicile\nFund domicile' },
    }
    for (const [key, { texts = [], fields }] of Object.entries(expectations)) {
      await row(page, key).locator('td.caret-col button').click()
      await settle(page)
      if (key === 'EUNL.DE') {
        const reason = await page.locator('.chart').innerText()
        check(reason.includes('Could not load daily history'), `fehlende Kursreihe ohne Grund im Kursverlauf: ${reason}`)
        await ctx.shot(page, 'no-series')
      }
      const tabs = await page.getByRole('tab').allInnerTexts()
      const wanted = key === 'EUNL.DE' ? ['Price history', 'Details', 'Countries', 'Sectors'] : ['Price history', 'Details']
      check(JSON.stringify(tabs) === JSON.stringify(wanted), `${key}: Reiter ${JSON.stringify(tabs)} statt ${JSON.stringify(wanted)}`)
      await openTab(page, 'Details')
      const detail = page.locator('.drilldown').first()
      check(await detail.isVisible(), `${key}: Detailbereich öffnet nicht`)
      const text = await detail.innerText()
      for (const expected of texts) check(text.includes(expected), `${key}: „${expected}“ fehlt im Detailbereich`)
      if (fields !== undefined) {
        const shown = (await detail.locator('.open-details').innerText()).trim()
        check(shown === fields, `${key}: Felder „${shown.replace(/\n/g, ' | ')}“ statt „${fields.replace(/\n/g, ' | ')}“`)
      }
      check(/Source as of: [A-Z][a-z]{2} \d{1,2}, \d{4}/.test(text), `${key}: kein Stand der Quelle im englischen Datumsformat`)
      await ctx.shot(page, key.replace(/[^A-Za-z0-9]/g, ''))
      await row(page, key).locator('td.caret-col button').click()
      await settle(page)
    }
    // Länder und Sektoren: übersetzte Namen, der Rest auf 100 Prozent und der
    // eigene Stand der Bestände, je Sprache.
    const weightings = {
      'en-GB': {
        Countries: 'As of Jul 31, 2026\nUnited States\n70.50 %\nJapan\n5.70 %\nUnited Kingdom\n3.60 %\nCanada\n3.20 %\nOther\n17.00 %',
        Sectors: 'As of Jul 31, 2026\nTechnology\n34.90 %\nFinance\n16.40 %\nConsumer non-cyclicals\n10.80 %\nHealthcare\n9.60 %\nOther\n28.30 %',
      },
      'de-DE': {
        Länder: 'Stand: 31.07.2026\nUSA\n70,50 %\nJapan\n5,70 %\nVereinigtes Königreich\n3,60 %\nKanada\n3,20 %\nÜbrige\n17,00 %',
        Sektoren: 'Stand: 31.07.2026\nTechnologie\n34,90 %\nFinanzen\n16,40 %\nNichtzyklischer Konsum\n10,80 %\nGesundheit\n9,60 %\nÜbrige\n28,30 %',
      },
    }
    for (const [locale, sections] of Object.entries(weightings)) {
      const localized = await ctx.page('/', { locale })
      await row(localized, 'EUNL.DE').locator('td.caret-col button').click()
      for (const [name, expected] of Object.entries(sections)) {
        await openTab(localized, name)
        const shown = (await localized.locator('.weights').allInnerTexts()).join(' || ').replace(/\n+/g, '\n')
        check(shown === expected, `${locale}: ${name} „${shown.replace(/\n/g, ' | ')}“`)
        await ctx.shot(localized, `${locale.slice(0, 2)}-${name}`)
      }
      await localized.context().close()
    }
  })

  await way('W5', 'Kursverlauf', {}, async (ctx) => {
    const page = await ctx.page('/')
    await row(page, 'DE0001102531').locator('td.name button').first().click()
    await settle(page)
    const panel = page.locator('.instrument-row', { hasText: 'DE0001102531' }).locator('xpath=following-sibling::tr[1]')
    check(await panel.locator('.chart').isVisible(), 'Kursverlauf öffnet nicht direkt unter der Zeile')
    check(await panel.locator('.price').innerText() === '99.42 EUR', 'aktueller Kurs fehlt im Kopf')
    check(await panel.getByRole('button', { name: '1M' }).getAttribute('aria-pressed') === 'true', 'Vorgabe ist nicht ein Monat')
    const ranges = await panel.getByRole('group', { name: 'Period' }).getByRole('button').allInnerTexts()
    check(ranges.join() === '1W,1M,3M,1Y,Max', `Zeiträume: ${ranges}`)
    await ctx.shot(page, 'open')
    // Der Verlauf der Vorlage endet am 2026-08-27; „Max“ zeigt ihn sicher.
    await panel.getByRole('button', { name: 'Max' }).click()
    await settle(page)
    const chart = panel.getByRole('img', { name: 'Price history DE0001102531, Max' })
    check(await chart.isVisible(), 'Diagramm fehlt oder trägt keinen Namen')
    check(await panel.getByRole('button', { name: 'Max' }).getAttribute('aria-pressed') === 'true', 'aktiver Zeitraum nicht gekennzeichnet')
    const table = await page.locator('.table .scroll').evaluate((element) => ({ inner: element.clientWidth, content: element.scrollWidth }))
    const width = (await chart.boundingBox()).width
    check(table.content <= table.inner, `Diagramm drückt die Tabelle auseinander: ${JSON.stringify(table)}`)
    check(width > table.inner - 80, `Diagramm nutzt die Tabellenbreite nicht: ${width} von ${table.inner} px`)
    await page.waitForTimeout(1200)
    check((await accentPixels(chart)).count > 200, 'kein Kurs in der Akzentfarbe gezeichnet')
    await checkEndMark(chart, 'breites Fenster')
    const daily = (await api(state.server, '/quote/DE0001102531/daily?period=max')).body
    check(Array.isArray(daily) && daily.length === 3 && daily.at(-1).close === 99.42,
      `Tagesreihe der Anleihe stimmt nicht: ${JSON.stringify(daily).slice(0, 120)}`)
    await ctx.shot(page, 'bond-max')

    // Ein Jahr Tageskurse gibt die Vorlage nicht her — die Antwort ist hier gestellt.
    const start = Date.parse('2025-09-01')
    const year = Array.from({ length: 360 }, (_, index) => ({
      ...daily[0],
      date: new Date(start + index * 86_400_000).toISOString().slice(0, 10),
      close: 100 + index / 20 + 4 * Math.sin(index / 15),
    }))
    await page.route('**/daily?*', (route) => route.fulfill({ json: year }))
    await panel.getByRole('button', { name: '1Y' }).click()
    await settle(page)
    const change = (await panel.locator('.period-change').innerText()).replace(/^In this period\s+▲ /, '')
    check(/^\+1\d\.\d\d %$/.test(change), `Veränderung des Jahres stimmt nicht: ${change}`)
    check(/^▼ -\d+\.\d\d % since \d\d\/\d\d$/.test((await panel.locator('.day-change').innerText()).replace(/\s+/g, ' ')),
      `Veränderung zum letzten Schlusskurs stimmt nicht: ${await panel.locator('.day-change').innerText()}`)
    const yearChart = panel.getByRole('img', { name: `Price history DE0001102531, 1Y: ${change}` })
    check(await yearChart.isVisible(), 'Name des Diagramms nennt Zeitraum und Veränderung nicht')
    await page.waitForTimeout(1200)
    await ctx.shot(page, 'year-tooltip', yearChart)
    // Am letzten Punkt: Das Bild zeigt, dass der Tooltip den Kurs nur einmal nennt.
    const area = await yearChart.boundingBox()
    await ctx.shot(page, 'last-tooltip', yearChart, { x: area.width - 8, y: area.height / 3 })
    // Das Canvas kennt keine CSS-Variablen: Nach dem Wechsel muss neu gezeichnet sein.
    await page.evaluate(() => { document.documentElement.dataset.theme = 'ocean' })
    await page.waitForTimeout(1200)
    check((await accentPixels(yearChart)).count > 200, 'nach dem Theme-Wechsel zeichnet das Diagramm nicht in den neuen Farben')
    await ctx.shot(page, 'year-ocean')
    // Ein zweites Asset öffnet zusätzlich; ein Klick auf die Zeile schließt es wieder.
    await row(page, 'EUNL.DE').click()
    await settle(page)
    check(await page.locator('.details-row').count() === 2, 'zwei Assets lassen sich nicht zugleich öffnen')
    await ctx.shot(page, 'two-open')
    await row(page, 'EUNL.DE').click()
    await settle(page)
    check(await page.locator('.details-row').count() === 1, 'Klick auf die Zeile schließt den Bereich nicht')
    // Bei mittlerer Breite rollt die Tabelle seitlich; der Bereich bleibt im Bild.
    const desktop = page.viewportSize()
    const outOfView = () => page.locator('.table .scroll').evaluate((box) => {
      const frame = box.getBoundingClientRect()
      return ['.drilldown', '.price', '.period-change', '[role="group"]', 'canvas'].filter((selector) => {
        const part = box.querySelector(`.details-row ${selector}`)?.getBoundingClientRect()
        return !part || part.left < frame.left || part.right > frame.right
      })
    })
    for (const width of [820, 1024]) {
      await page.setViewportSize({ width, height: 1000 })
      await settle(page)
      const scrollable = await page.locator('.table .scroll').evaluate((box) => box.scrollWidth - box.clientWidth)
      check(width !== 820 || scrollable > 0, 'bei 820 px rollt die Tabelle nicht, die Prüfung sagt nichts aus')
      check((await outOfView()).length === 0, `bei ${width} px außerhalb des Bilds: ${await outOfView()}`)
      await page.locator('.table .scroll').evaluate((box) => { box.scrollLeft = box.scrollWidth })
      check((await outOfView()).length === 0, `bei ${width} px nach dem Rollen außerhalb des Bilds: ${await outOfView()}`)
      await page.locator('.table .scroll').evaluate((box) => { box.scrollLeft = 0 })
      await page.waitForTimeout(1200)
      await ctx.shot(page, `medium-${width}`)
    }
    await page.setViewportSize(desktop)
    // Ein einzelner Kurs ergibt keine Linie und steht als Text da.
    await page.route('**/daily?*', (route) => route.fulfill({ json: daily.slice(-1) }))
    await panel.getByRole('button', { name: '1W' }).click()
    await settle(page)
    const single = await panel.innerText()
    check(/Only one price in the selected range so far: 99\.42 EUR/.test(single), `einzelner Kurs steht nicht als Text da: ${single}`)
  })

  await way('W6', 'Manuelle Eingabe', {
    http: [{ status: 422, url: '/instruments/' }, noSeries],
    console: [/useOverrides\.save/, noSeriesLog],
  }, async (ctx) => {
    const fund = 'DE0009848119'
    const open = async () => {
      const page = await ctx.page('/')
      await row(page, fund).locator('td.caret-col button').click()
      await openTab(page, 'Details')
      return page
    }
    const field = (page, label) => page.locator('.drilldown dl > div', { hasText: label })
    let page = await open()
    // Was die Quelle liefert, ist nicht editierbar: Der Anbieter kommt aus
    // der Datei und hat kein Eingabefeld.
    check(await field(page, 'Fund provider').locator('.detail-editor__text').count() === 0,
      'gelieferter Anbieter lässt sich überschreiben')
    // Text: der Fondssitz, den die Datei nicht liefert.
    await field(page, 'Fund domicile').locator('.detail-editor__text').click()
    await page.keyboard.type('Sichtpruefung Land')
    await page.keyboard.press('Enter')
    await settle(page)
    await page.close()
    page = await open()
    check((await field(page, 'Fund domicile').innerText()).includes('Sichtpruefung Land'),
      'manueller Sitz übersteht das Neuladen nicht')
    const stored = await paper(fund)
    check(stored?.details?.fund_domicile?.origin === 'manual', 'API meldet den Sitz nicht als manuell')
    await ctx.shot(page, 'entered')
    await field(page, 'Fund domicile').getByTitle('Remove your entry').click()
    await settle(page)
    const cleared = await paper(fund)
    check(cleared?.details?.fund_domicile?.manual_value === null, 'Eingabe lässt sich nicht entfernen')
    await ctx.shot(page, 'removed')

    // Zahl: die TER des Fonds, die die Datei nicht liefert.
    // Die Zahl ist selbst der Knopf; „Edit …“ steht in seinem `title`.
    await field(page, 'Total expense ratio').getByTitle(/^Edit/).click()
    await page.keyboard.type('0.65')
    await page.keyboard.press('Enter')
    await settle(page)
    check((await paper(fund))?.details?.ter?.manual_value === 0.65, 'manuelle TER nicht gespeichert')
    await ctx.shot(page, 'number')
    await field(page, 'Total expense ratio').getByTitle('Remove your entry').click()
    await settle(page)
    check((await paper(fund))?.details?.ter?.manual_value === null, 'manuelle TER lässt sich nicht entfernen')

    // Eine abgelehnte Eingabe nennt ihren Grund übersetzt (T-139): Einen
    // Fondssitz über 1000 Zeichen lehnt die API mit `detail_text_required` ab.
    // Bis T-139 kam ein deutscher Satz, und die Oberfläche zeigte nur
    // „… failed“ ohne Grund. Zahlen begrenzt schon der Editor selbst.
    await field(page, 'Fund domicile').locator('.detail-editor__text').click()
    await page.keyboard.insertText('x'.repeat(1001))
    await page.keyboard.press('Enter')
    await settle(page)
    const rejected = await page.locator('body').innerText()
    // „1000“ kommt als `params.max_length` aus dem Backend, nicht aus dem Katalog.
    check(rejected.includes('Fund domicile: a non-empty text is required here (at most 1,000 characters)'),
      'abgelehnter Fondssitz nennt keinen übersetzten Grund mit Beschriftung')
    check(!rejected.includes('fund_domicile'), 'Meldung nennt den internen Feldnamen')
    check((await paper(fund))?.details?.fund_domicile?.manual_value == null, 'zu langer Fondssitz wurde gespeichert')
    await ctx.shot(page, 'rejected')
    // Ein Ja/Nein-Feld gibt es im Offline-Profil nicht: Welche Felder es gibt,
    // deklariert die Quelle, und das YAML-Plugin kennt keines.
  })

  await way('W7', 'Aktualisieren', {}, async (ctx) => {
    const fetchedAt = async (key) => (await paper(key))?.latest_fetched_at
    const page = await ctx.page('/')
    const before = await fetchedAt('EUNL.DE')
    await page.waitForTimeout(1100)
    await row(page, 'EUNL.DE').getByTitle('Refresh').click()
    await settle(page)
    const afterOne = await fetchedAt('EUNL.DE')
    check(afterOne > before, `Zeilen-Refresh: Abrufzeitpunkt rückt nicht vor (${before} → ${afterOne})`)
    const othersBefore = await fetchedAt('APC.DE')
    await page.waitForTimeout(1100)
    // Offline antwortet der Server sofort; gebremst ist der Ladezustand zu sehen.
    await page.route('**/refresh', async (route) => {
      await new Promise((done) => setTimeout(done, 1200))
      await route.continue()
    })
    await page.getByRole('button', { name: 'Refresh all' }).click()
    await page.waitForTimeout(400)
    const progress = page.getByRole('progressbar', { name: 'Loading data' })
    const refreshAll = page.getByRole('button', { name: 'Refresh all' })
    check(await refreshAll.isDisabled(), '„Alle aktualisieren“ ist während des Abrufs nicht gesperrt')
    check(await refreshAll.locator('.n-base-loading').count() === 0, '„Alle aktualisieren“ dreht einen Spinner zusätzlich zur Leiste')
    check(await progress.isVisible(), 'beim Aktualisieren läuft oben keine Fortschrittsleiste')
    check((await progress.boundingBox()).y === 0, 'Fortschrittsleiste steht nicht am oberen Rand')
    await ctx.shot(page, 'progress')
    await page.waitForTimeout(1500)
    await settle(page)
    const othersAfter = await fetchedAt('APC.DE')
    check(await refreshAll.isEnabled(), '„Alle aktualisieren“ bleibt nach dem Abruf gesperrt')
    check(await progress.count() === 0, 'Fortschrittsleiste bleibt nach dem Aktualisieren stehen')
    check(othersAfter > othersBefore, `„Alle aktualisieren“: Abrufzeitpunkt rückt nicht vor (${othersBefore} → ${othersAfter})`)
    await ctx.shot(page, 'refreshed')
  })

  await way('W8', 'Löschen', {}, async (ctx) => {
    const page = await ctx.page('/')
    const target = 'APC.DE'
    const dialog = page.getByRole('dialog', { name: 'Delete asset?' })
    const ask = () => row(page, target).getByTitle('Delete').click()
    await checkCancellations(dialog, ask)
    await settle(page)
    check(await row(page, target).count() === 1, 'Abbrechen hat gelöscht')
    await ask()
    await checkCancelFocused(dialog)
    check((await dialog.innerText()).includes('price point'), 'Löschdialog nennt die Kurspunkte nicht')
    const colors = await dialog.getByRole('button', { name: 'Delete' }).evaluate((button) => {
      const probe = document.body.appendChild(document.createElement('i'))
      probe.style.color = 'rgb(var(--status-out))'
      const danger = getComputedStyle(probe).color
      probe.remove()
      return { button: getComputedStyle(button).backgroundColor, danger }
    })
    check(colors.button === colors.danger, `„Delete“ trägt ${colors.button} statt der Fehlerfarbe ${colors.danger}`)
    await ctx.shot(page, 'dialog')
    await page.getByRole('dialog').getByRole('button', { name: 'Delete' }).click()
    await settle(page)
    check(await row(page, target).count() === 0, 'Bestätigen hat nicht gelöscht')
    const left = (await api(state.server, '/instruments')).body
    check(left.length === PAPERS.length - 1 && !left.some((item) => item.symbol === target),
      'API zeigt das gelöschte Papier noch')
    // Nur lesend in die Datei sehen: Ein Abruf über die API legte das
    // gelöschte Papier auf Anfrage neu an (`ensure_instrument`).
    const orphans = readOnlyCount(state.dataDir,
      'SELECT COUNT(*) AS n FROM quotes WHERE instrument_id NOT IN (SELECT id FROM instruments)')
    check(orphans === 0, `${orphans} Kurspunkte ohne Papier übrig`)
    await ctx.shot(page, 'deleted')
  })

  await way('W9', 'Börsen', {}, async (ctx) => {
    const page = await ctx.page('/#/exchanges')
    const rows = page.locator('tbody tr')
    // Das Offline-Profil deckt nur XETR ab; erst mit den nicht abgedeckten
    // Börsen gibt es eine Liste, die der Filter verkleinern kann.
    check(await rows.count() === 1, `Offline-Profil sollte genau eine Börse abdecken (${await rows.count()})`)
    const intro = await page.locator('main').innerText()
    check(intro.includes('Trading venues'), 'Überschrift fehlt')
    check(intro.includes('SAP.XETR. The YAML file only provides'), 'Satz zur YAML-Datei fehlt oder klebt am vorigen')
    await page.getByRole('switch', { name: 'Show exchanges not covered' }).click()
    await settle(page)
    const all = await rows.count()
    check(all > 1, 'nicht abgedeckte Börsen erscheinen nicht')
    await page.getByPlaceholder('Search MIC, venue or source').fill('XETR')
    await settle(page)
    const filtered = await rows.count()
    check(filtered > 0 && filtered < all, `Filter wirkt nicht (${all} → ${filtered})`)
    check((await rows.first().innerText()).includes('XETR'), 'gefilterte Zeile nennt XETR nicht')
    await ctx.shot(page, 'filtered')
  })

  await way('W10', 'Analyse', {}, async (ctx) => {
    const page = await ctx.page('/#/analysis')
    await page.getByPlaceholder('ISIN or symbol (e.g. EUNL.DE)').fill('IE00B4L5Y983')
    await page.getByRole('button', { name: 'Analyze' }).click()
    await page.waitForTimeout(1500)
    await settle(page)
    const text = await page.locator('main').innerText()
    check(text.includes('answered'), 'keine Quelle mit Status „answered“')
    check(text.includes('yaml-file'), 'gemessene Quelle yaml-file fehlt')
    check(await page.locator('.unusable').count() === 0, 'arbeitende Quellen stehen als gestört da')
    await ctx.shot(page, 'measured')
  })

  await way('W24', 'Gestörte Quellen', {}, async (ctx) => {
    // Beide Plugins schreiben einen erfundenen Schlüssel in ihre Ausnahme (T-194).
    const secret = 'SECRET-TOKEN-123'
    const directory = offlineDataDir()
    mkdirSync(join(directory, 'plugins'))
    for (const [name, method] of [['no-start', '__init__'], ['no-answer', 'resolve']]) {
      writeFileSync(join(directory, 'plugins', `${name.replace('-', '_')}.py`), [
        'from stockinfo_plugin import Resolver',
        'class Broken(Resolver):',
        `    name = "${name}"`,
        '    api_version = 2',
        '    SUPPORTED_KINDS = frozenset({"listed"})',
        '    SUPPORTED_TYPES = frozenset({"etf"})',
        '    def handles(self, request): return True',
        '    def resolve(self, request): return None',
        `    def ${method}(self, *_): raise RuntimeError("401 for https://api.example/?api_key=${secret}")`,
        'SOURCES = [Broken]',
      ].join('\n'))
    }
    writeFileSync(join(directory, 'sources.yaml'), [
      'resolvers: [no-start, no-answer, yaml-file]', 'quotes: [yaml-file, missing]', 'daily: [yaml-file]',
      'fx: []', 'etf_meta: []', 'providers:', '  yaml-file:',
      `    path: ${join(directory, 'assets-standalone.yaml')}`, '',
    ].join('\n'))
    const main = state.server
    state.server = await startServer(directory, dist)
    try {
      for (const [locale, placeholder, button, expected] of [
        ['en-US', 'ISIN or symbol (e.g. EUNL.DE)', 'Analyze',
          ['the source could not answer. The server log names the reason.', 'The source could not be started.', 'This source does not exist.']],
        ['de-AT', 'ISIN oder Symbol (z.B. EUNL.DE)', 'Analysieren',
          ['konnte die Quelle nicht antworten. Das Serverprotokoll nennt den Grund.', 'Die Quelle ließ sich nicht starten.', 'Diese Quelle gibt es nicht.']],
      ]) {
        const page = await ctx.page('/#/analysis', { locale, viewport: locale === 'de-AT' ? { width: 390, height: 844 } : VIEWPORT })
        await page.getByPlaceholder(placeholder).fill('IE00B4L5Y983')
        await page.getByRole('button', { name: button }).click()
        await page.locator('tr.error').waitFor({ timeout: 5000 })
        await settle(page)
        const text = await page.locator('main').innerText()
        for (const sentence of expected) check(text.includes(sentence), `„${sentence}“ fehlt`)
        check(!text.includes(secret), 'der Schlüssel steht auf der Seite')
        const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
        check(overflow <= 0, `Seite ist ${overflow} px zu breit`)
        await page.locator('.unusable').scrollIntoViewIfNeeded()
        await ctx.shot(page, locale)
      }
      check(state.server.lines.join('').includes(secret), 'der volle Text fehlt im Serverprotokoll')
    } finally {
      await stopServer(state.server)
      state.server = main
    }
  })

  await way('W11', 'Devisen', {
    http: [{ status: 404, url: '/fx' }],
    console: [/fx|rate/i],
  }, async (ctx) => {
    const page = await ctx.page('/#/fx')
    // Per Tastatur wählen: Die Liste zeichnet nur sichtbare Einträge, und
    // geschlossene Menüs bleiben im DOM. Pfeiltaste bis zur Währung, dann Enter.
    const choose = async (label, currency) => {
      await page.getByLabel(label, { exact: true }).click()
      await page.waitForTimeout(200)
      const pending = page.locator('.n-base-select-menu:visible .n-base-select-option--pending')
      const atCurrency = async () => (await pending.count()) > 0 && (await pending.first().innerText()).trim() === currency
      // Nach jeder Taste ein Bild abwarten: Die Liste zeichnet erst dann nach,
      // sonst läuft die gesuchte Währung ungesehen durch. Am Ende beginnt sie
      // wieder von vorn, abwärts genügt also.
      for (let step = 0; step < 60 && !(await atCurrency()); step += 1) {
        await page.keyboard.press('ArrowDown')
        await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
      }
      check(await atCurrency(), `${currency} nicht in der Auswahl ${label}`)
      await page.keyboard.press('Enter')
      await page.waitForTimeout(300)
    }
    await choose('Base', 'CAD')
    await choose('Quote', 'EUR')
    await page.getByRole('button', { name: 'Convert' }).click()
    await settle(page)
    const text = await page.locator('main').innerText()
    // Unter eins bleiben vier gültige Ziffern stehen.
    check(text.includes('1 CAD = 0.6412 EUR'), 'CAD→EUR zeigt nicht 0,6412')
    check(text.includes('yaml-file'), 'Quelle des Kurses fehlt')
    const rate = (await api(state.server, '/fx?base=CAD&quote=EUR')).body
    check(rate.rate === 0.6412, `API liefert ${rate.rate} statt 0,6412`)
    await ctx.shot(page, 'cad-eur')
    const shownTime = text
    // Ein Paar, das die Offline-Datei nicht führt.
    await choose('Base', 'EUR')
    await choose('Quote', 'USD')
    await page.getByRole('button', { name: 'Convert' }).click()
    await page.waitForTimeout(1200)
    check((await page.locator('body').innerText()).includes('None of the configured sources carries the rate EUR/USD'),
      'keine verständliche Meldung für ein unbekanntes Paar')
    await ctx.shot(page, 'unknown-pair')
    // Zuletzt, damit die Schritte davor laufen: Die Datei pflegt den Kurs mit
    // `as_of: 2026-08-27T17:30+02:00`. Gezeigt werden muss dieser Zeitpunkt,
    // nicht der des Abrufs.
    check(rate.quote_time.startsWith('2026-08-27') && shownTime.includes('Aug 27, 2026'),
      `Kurszeitpunkt ist der Abruf (${rate.quote_time}), nicht as_of der Quelle — App-Fehler, Folgeticket`)
  })

  // Was der eigene Server hier nicht von sich aus zeigt, liefert die Route.
  await way('W22', 'Meldungen und kleine Kurse', {
    http: [{ status: 500, url: '/env' }],
    console: [/useEnvironment|useCopy/],
  }, async (ctx) => {
    const page = await ctx.page('/')
    await page.route('**/env', (route) => route.fulfill({ status: 500, json: {} }))
    await page.route('**/sources', async (route) => {
      const answer = await (await route.fetch()).json()
      const params = { stamped: 'aaaaaaaaaaaa', running: 'bbbbbbbbbbbb' }
      await route.fulfill({ json: { ...answer, provenance_warning: { code: 'provenance_mismatch', params } } })
    })
    await page.route('**/instruments', async (route) => {
      const list = await (await route.fetch()).json()
      await route.fulfill({ json: list.map((item, index) => (index ? item : { ...item, latest_price: 0.000014 })) })
    })
    await page.reload()
    await settle(page)
    check((await page.locator('.instrument-row').allInnerTexts()).some((text) => text.includes('0.000014')),
      'Kurs 0,000014 steht nicht in der Übersicht')
    await ctx.shot(page, 'small-price')

    await page.evaluate(() => {
      Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true })
      document.execCommand = () => false
    })
    await page.locator('.instrument-action--json').first().click()
    await settle(page)
    await page.getByRole('button', { name: 'Copy URL' }).click()
    const failed = page.getByRole('dialog').getByRole('status')
    await failed.filter({ hasText: 'Copying did not work' }).waitFor({ timeout: 3000 })
    await ctx.shot(page, 'copy-failed')
    await page.keyboard.press('Escape')

    for (const [tab, expected] of [
      ['environment', 'Could not load environment'],
      ['backups', 'created with other quote sources'],
      ['links', `${state.server.base}/`],
    ]) {
      await page.goto(`${state.server.base}/#/settings?tab=${tab}`)
      await settle(page)
      check((await page.locator('main').innerText()).includes(expected), `Reiter ${tab} zeigt nicht „${expected}“`)
      await ctx.shot(page, tab)
    }
  })

  await way('W12', 'Einstellungen', {}, async (ctx) => {
    let page = await ctx.page('/#/settings?tab=appearance')
    check(await page.getByRole('heading', { name: 'Settings', exact: true }).count() === 0, 'Einstellungen haben eine Seitenüberschrift')
    const theme = page.getByRole('group', { name: 'Theme' }).getByRole('button', { name: 'Paper' })
    await theme.click()
    await settle(page)
    const chosen = await page.locator('html').getAttribute('data-theme')
    check(chosen === 'paper', `Klick auf „Paper“ setzt ${chosen}`)
    await page.reload()
    await settle(page)
    check(await page.locator('.ux-themepicker__tile', { hasText: 'Paper' }).getAttribute('aria-pressed') === 'true',
      'gewähltes Thema übersteht das Neuladen nicht')
    check(await page.locator('html').getAttribute('data-theme') === chosen, 'Thema nach Neuladen anders')
    await ctx.shot(page, 'theme')
    await page.locator('.ux-themepicker__tile', { hasText: 'MangoLila' }).click()
    await settle(page)
    // Eine Palette, die es nicht mehr gibt, fällt auf die Systemvorgabe (hier dunkel).
    await page.evaluate(() => localStorage.setItem('stockinfo-theme', 'neon'))
    await page.reload()
    await settle(page)
    check(await page.locator('html').getAttribute('data-theme') === 'mangolila', 'alter Themenname fällt nicht auf die Vorgabe')

    await page.goto(`${state.server.base}/#/settings?tab=language`)
    await settle(page)
    await checkSettingsTabs(page, 'Englisch')
    await page.getByRole('button', { name: 'German' }).click()
    await settle(page)
    await checkSettingsTabs(page, 'nach dem Wechsel auf Deutsch')
    const pressed = await page.getByRole('group', { name: 'Sprache' }).locator('[aria-pressed=true]').allInnerTexts()
    check(pressed.join() === 'Deutsch', `aktive Sprache ist nicht gekennzeichnet: „${pressed}“`)
    await page.locator('.n-tabs-tab', { hasText: 'Backup' }).click()
    await settle(page)
    check(page.url().endsWith('#/settings?tab=backups'), `Reiter steht nicht in der Adresse: ${page.url()}`)
    await page.goBack()
    await settle(page)
    check(page.url().endsWith('#/settings?tab=language'), `Zurück führt nicht zum vorigen Reiter: ${page.url()}`)
    // Reiter mit der Tastatur wechseln; der Fokus geht mit.
    await page.getByRole('tab', { name: 'Sprache' }).press('End')
    await settle(page)
    check(page.url().endsWith('#/settings?tab=about'), `Taste „Ende“ führt nicht zum letzten Reiter: ${page.url()}`)
    check(await page.getByRole('tab', { name: 'About' }).evaluate((tab) => tab === document.activeElement),
      'Fokus steht nach dem Wechsel per Tastatur nicht auf dem Reiter')
    await ctx.shot(page, 'tab-focus')
    await checkTabFocusRing(page, 'About')
    await page.getByRole('tab', { name: 'About' }).press('Home')
    await settle(page)
    const firstTab = await page.getByRole('tab').first().innerText()
    check(await page.getByRole('tab', { name: firstTab }).evaluate((tab) => tab === document.activeElement),
      `Taste „Pos1“ führt nicht zum ersten Reiter „${firstTab}“`)
    await ctx.shot(page, 'tab-focus-first')
    await checkTabFocusRing(page, firstTab)
    // Jeder Druck wechselt um genau einen Reiter, an den Enden im Kreis.
    const tabCount = await page.getByRole('tab').count()
    for (let step = 1; step <= tabCount; step += 1) await checkTabKey(page, 'ArrowRight', step % tabCount)
    for (let step = 1; step <= tabCount; step += 1) await checkTabKey(page, 'ArrowLeft', tabCount - step)
    await page.goto(`${state.server.base}/#/settings?tab=language`)
    await settle(page)
    await page.reload()
    await settle(page)
    check((await page.locator('nav, header').first().innerText()).includes('Einstellungen'), 'Deutsch übersteht das Neuladen nicht')
    await ctx.shot(page, 'language-de')
    await page.getByRole('button', { name: 'Englisch' }).click()
    await settle(page)
    check((await page.locator('nav, header').first().innerText()).includes('Settings'), 'zurück auf Englisch klappt nicht')

    page = await ctx.page('/#/settings?tab=environment')
    check((await page.locator('main').innerText()).includes(join(state.dataDir, 'stockinfo.db')),
      'Umgebung nennt den Datenbankpfad der Instanz nicht')
    // Vorgabe 6 Stunden, seit T-136 als wirksames Intervall in Minuten.
    check((await page.locator('main').innerText()).includes('at startup and then every 360 minutes'),
      'Umgebung nennt Startlauf und Refresh-Intervall in Minuten nicht')
    await ctx.shot(page, 'environment')
    page = await ctx.page('/#/settings?tab=links')
    check(await page.getByRole('link', { name: 'Swagger UI (/docs)' }).count() === 1, 'Link zur Swagger UI fehlt')
    await ctx.shot(page, 'links')
    // Die API-Dokumentation zeigt jeden Endpunkt und lädt nichts von fremden Servern (T-195).
    const requested = []
    page.on('request', (request) => requested.push(request.url()))
    await page.goto(`${state.server.base}/docs`)
    await page.locator('.opblock').first().waitFor({ timeout: 10000 })
    const { paths } = (await api(state.server, '/openapi.json')).body
    const operations = Object.values(paths).flatMap((path) => Object.keys(path)).length
    check(await page.locator('.opblock').count() === operations, `/docs zeigt nicht alle ${operations} Endpunkte`)
    const foreign = requested.filter((url) => !url.startsWith(state.server.base) && !url.startsWith('data:'))
    check(foreign.length === 0, `/docs lädt fremde Adressen: ${foreign.join(', ')}`)
    await ctx.shot(page, 'api-docs')
    page = await ctx.page('/#/settings?tab=about')
    const version = (await api(state.server, '/health')).body.version
    check((await page.locator('body').innerText()).includes(version), `Über/Fußzeile nennt die Version ${version} nicht`)
    const footer = page.locator('footer')
    check(await footer.getByRole('link', { name: 'About StockInfo' }).getAttribute('href') === '#/settings?tab=about',
      'Statuszeile verweist nicht auf „About“')
    check(await footer.getByRole('link', { name: 'GitHub repo' }).count() === 1, 'Statuszeile verweist nicht auf das Repo')
    const { length: count } = (await api(state.server, '/instruments')).body
    const expected = { 0: 'no instruments', 1: 'one instrument' }[count] ?? `${count} instruments`
    const shown = await footer.locator('.ux-statusbar__strong').innerText()
    check(shown.split(' · ')[0] === expected, `Statuszeile nennt „${shown}“ statt „${expected}“`)
    await ctx.shot(page, 'about')
    const about = page.locator('.ux-about')
    const targets = await about.getByRole('link').evaluateAll((links) => links.map((link) => link.href))
    for (const [index, ending] of ['/LICENSE', `${state.server.base}/stockinfo-source.tgz`, '/LICENSING.md', '/haftungsausschluss-disclaimer-finanzinhalte/', 'www.mangolila.at/'].entries()) {
      check(targets[index]?.endsWith(ending), `„About“: Verweis ${index + 1} führt nach ${targets[index]} statt auf ${ending}`)
    }
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      about.getByRole('link', { name: 'Source code of this version' }).click(),
    ])
    const listing = spawnSync('tar', ['-tzf', await download.path()], { encoding: 'utf-8' }).stdout.split('\n')
    for (const file of ['LICENSE', 'pyproject.toml', 'app/main.py', 'dashboard/package.json', 'docker/Dockerfile']) {
      check(listing.includes(`stockinfo/${file}`), `Quellarchiv enthält ${file} nicht`)
    }
    const bundled = await (await fetch(`${state.server.base}/third-party-licenses.txt`)).text()
    for (const name of ['@vue/runtime-core', 'naive-ui', 'chart.js', '@mmit/ux-foundation']) {
      check(new RegExp(`^Name: ${name}$`, 'm').test(bundled), `Lizenzhinweise des Bündels nennen ${name} nicht`)
    }
    check((await about.locator('address').innerText()).includes('6363 Westendorf'), '„About“ nennt die Anschrift nicht')
    // Geladen und passend zum Theme: Ein falscher Pfad zeigte nur eine leere Fläche.
    const logo = about.getByRole('presentation')
    for (const [tone, theme] of [['light', 'Paper'], ['dark', 'MangoLila']]) {
      await page.locator('.n-tabs-tab', { hasText: 'Appearance' }).click()
      await page.locator('.ux-themepicker__tile', { hasText: theme }).click()
      await page.locator('.n-tabs-tab', { hasText: 'About' }).click()
      await settle(page)
      const image = await logo.evaluate((element) => ({ src: element.src, width: element.naturalWidth }))
      check(image.src.endsWith(`-logo-${tone}.png`) && image.width > 0, `Logo in „${theme}“: ${JSON.stringify(image)}`)
      await ctx.shot(page, `about-${tone}`)
    }
  })

  await way('W13', 'Sicherung', {}, async (ctx) => {
    let page = await ctx.page('/#/settings?tab=environment')
    const hintStyle = () => page.locator('.hint').first().evaluate((element) => {
      const { fontSize, color, maxWidth, margin } = getComputedStyle(element)
      return JSON.stringify({ fontSize, color, maxWidth, margin })
    })
    const neighbourStyle = await hintStyle()
    await page.locator('.n-tabs-tab', { hasText: 'Backup' }).click()
    await settle(page)
    const backupStyle = await hintStyle()
    check(backupStyle === neighbourStyle, `Hinweis unter Backup ${backupStyle}, unter Umgebung ${neighbourStyle}`)
    await page.getByRole('button', { name: 'Back up now' }).click()
    await settle(page)
    check(await page.locator('.backups__table tbody tr').count() === 1, 'Sicherung erscheint nicht in der Liste')
    await ctx.shot(page, 'list')
    const dialog = page.getByRole('dialog', { name: 'Restore?' })
    const schedule = dialog.getByRole('button', { name: 'Schedule' })
    const restores = []
    page.on('request', (request) => {
      if (request.method() === 'POST' && request.url().includes('/restore')) restores.push(request.url())
    })

    // Eine Sicherung mit fremder Quellenlage gibt es hier nur als Antwort.
    await page.route('**/backups', async (route) => {
      if (route.request().method() !== 'GET') return route.continue()
      const list = await (await route.fetch()).json()
      const reason = { code: 'backup_data_version_differ', params: {}, differences: [{ field: 'example', theirs: ['1'], ours: ['2'] }] }
      await route.fulfill({ json: { ...list, backups: list.backups.map((entry) => ({ ...entry, compatible: false, reason })) } })
    })
    await page.reload()
    await settle(page)
    await page.getByRole('button', { name: 'Restore' }).first().click()
    await checkCancelFocused(dialog)
    check(await schedule.isDisabled(), 'Unpassende Sicherung lässt sich ohne Häkchen vormerken')
    await ctx.shot(page, 'confirm-blocked')
    await dialog.getByRole('checkbox').click()
    check(await schedule.isEnabled(), 'Häkchen gibt „Schedule“ nicht frei')
    await ctx.shot(page, 'confirm-forced')
    await page.unroute('**/backups')
    await page.reload()
    await settle(page)

    const ask = () => page.getByRole('button', { name: 'Restore' }).first().click()
    await checkCancellations(dialog, ask)
    check(restores.length === 0, 'Abbrechen hat eine Wiederherstellung vorgemerkt')
    await ask()
    await checkCancelFocused(dialog)
    check((await dialog.innerText()).includes('restart'), 'Rückfrage nennt den Neustart nicht')
    await ctx.shot(page, 'confirm')
    await schedule.click()
    await settle(page)
    check((await page.locator('.backups__state--pending').innerText()).includes('restart is pending'),
      'vorgemerkte Wiederherstellung wird nicht angekündigt')
    await ctx.shot(page, 'pending')
    // Nach der Sicherung ändern: Dieses Papier muss nach dem Neustart zurück sein.
    const before = (await api(state.server, '/instruments')).body.map((item) => item.symbol).sort()
    check((await api(state.server, '/instruments/by-symbol/BTC-EUR', { method: 'DELETE' })).status === 204,
      'Papier ließ sich nicht löschen')
    await page.close()
    await stopServer(state.server)
    state.server = await startServer(state.dataDir, dist)
    check(state.server.lines.join('').includes('restore_completed'), 'Server meldet keine abgeschlossene Wiederherstellung')
    const after = (await api(state.server, '/instruments')).body.map((item) => item.symbol).sort()
    check(JSON.stringify(after) === JSON.stringify(before), `Stand nach Wiederherstellung ${after} statt ${before}`)
    page = await ctx.page('/#/settings?tab=backups')
    check(await page.locator('.backups__table tbody tr').count() === 2, 'Vorabsicherung vor dem Einspielen fehlt')
    check(await page.locator('.backups__state--pending').count() === 0, 'Hinweis auf Neustart bleibt stehen')
    await ctx.shot(page, 'restored')
  })

  await way('W14', 'Migration', {
    // Solange der Umzug aussteht, ist die App absichtlich nicht bereit.
    http: [{ status: 503, url: '/ready' }, { status: 503, url: '/migration/confirm' }],
  }, async (ctx) => {
    const legacyDir = offlineDataDir()
    const made = spawnSync(join(ROOT, '.venv', 'bin', 'python'),
      [join(ROOT, 'scripts', 'make_legacy_database.py'), join(legacyDir, 'stockinfo.db')], { cwd: ROOT })
    check(made.status === 0, `Altdatenbank nicht angelegt: ${made.stderr}`)
    const legacy = await startServer(legacyDir, dist)
    const main = state.server
    state.server = legacy
    try {
      const preview = (await api(legacy, '/migration')).body
      check(preview.pending === true && preview.migrating === 2 && preview.rejected?.[0]?.symbol === 'XYZ',
        `Vorschau stimmt nicht: ${JSON.stringify(preview).slice(0, 160)}`)
      const page = await ctx.page('/')
      const gate = await page.locator('body').innerText()
      check(gate.includes('The instruments need to be migrated'), 'Hinweis auf den Umzug fehlt')
      check(gate.includes('XYZ'), 'abgelehntes Papier fehlt in der Vorschau')
      await ctx.shot(page, 'preview')
      await page.getByRole('button', { name: 'Create backup now' }).click()
      await settle(page)
      check((await api(legacy, '/backups')).body.backups.length === 1, 'Sicherung aus dem Hinweis fehlt')
      // Ein gescheiterter Betriebsstart, mit dem Rumpf aus `docs/rest-core-contract.md`.
      await page.route('**/migration/confirm', (route) => route.fulfill({ status: 503, json: { detail: 'startup_failed' } }))
      await page.getByRole('button', { name: 'Run the migration now' }).click()
      await page.getByRole('button', { name: 'Start the service again' }).click()
      await settle(page)
      check((await page.locator('body').innerText()).includes('The server log names the reason'),
        'gescheiterter Wiederanlauf nennt keinen Grund')
      await ctx.shot(page, 'startup-failed')
      await page.unroute('**/migration/confirm')
      await page.reload()
      await settle(page)
      await page.getByRole('button', { name: 'Run the migration now' }).click()
      await page.waitForTimeout(1500)
      await settle(page)
      await ctx.shot(page, 'after-confirm')
      const report = (await api(legacy, '/migration/report')).body
      check(report.completed === true && report.rejected?.[0]?.symbol === 'XYZ', 'Bericht nach dem Umzug stimmt nicht')
      check((await api(legacy, '/ready')).status === 200, 'nach dem Umzug nicht bereit')
      await page.goto(`${legacy.base}/`)
      await settle(page)
      check(await page.locator('.instrument-row').count() === 2, 'Übersicht nach dem Umzug zeigt nicht die zwei Papiere')
      await ctx.shot(page, 'dashboard')
    } finally {
      state.server = main
      await stopServer(legacy)
    }
  })

  // Die Namensräume des Katalogs: Ein sichtbares `nav.settings` hieße, dass
  // eine Übersetzung fehlt.
  const catalogSpaces = [...readFileSync(join(ROOT, 'dashboard', 'src', 'i18n', 'en.ts'), 'utf8')
    .matchAll(/^ {2}([a-zA-Z]+)[,:]/gm)].map((match) => match[1])
  // Nicht nach Punkt oder Schrägstrich: `.env.example` ist ein Dateiname.
  const rawKey = new RegExp(`(?<![.\\w/-])(?:${catalogSpaces.join('|')})\\.[a-z][A-Za-z]*(?:\\.[a-zA-Z_]+)*\\b`)
  const views = ['/#/assets', '/#/exchanges', '/#/fx', '/#/analysis', '/#/help',
    ...['appearance', 'language', 'backups', 'environment', 'links', 'about'].map((tab) => `/#/settings?tab=${tab}`)]

  await way('W15', 'Sprachen', {}, async (ctx) => {
    check(catalogSpaces.length > 10, 'Katalog-Namensräume nicht gefunden')
    for (const locale of ['de-DE', 'en-US']) {
      for (const view of views) {
        const page = await ctx.page(view, { locale })
        const text = await page.locator('body').innerText()
        const found = text.match(rawKey)
        check(!found, `${locale} ${view}: roher Katalogschlüssel „${found?.[0]}“ sichtbar`)
        const navigation = await page.locator('header').first().innerText()
        check(navigation.includes(locale === 'de-DE' ? 'Einstellungen' : 'Settings'), `${locale} ${view}: Navigation nicht in ${locale}`)
        if (view === '/#/assets') {
          // Gattungen übersetzt (T-138), nicht als Rohwert `bond`/`fund`. Die Aktie
          // hat W8 gelöscht; die Pille steht per CSS in Großbuchstaben.
          const types = (await page.locator('.badge.type').allInnerTexts()).map((text) => text.toLowerCase())
          const expected = locale === 'de-DE' ? ['anleihe', 'fonds', 'krypto', 'index'] : ['bond', 'fund', 'crypto', 'index']
          for (const label of expected) check(types.includes(label), `${locale}: Gattung „${label}“ fehlt (${types.join(', ')})`)
        }
        await ctx.shot(page, `${locale}-${view.replace(/[^a-z]+/g, '-').replace(/^-|-$/g, '')}`)
        await page.context().close()
      }
    }
  })

  await way('W16', 'Schmale Ansicht', { http: [noSeries], console: [noSeriesLog] }, async (ctx) => {
    const narrow = { viewport: { width: 390, height: 844 } }
    const hintViews = new Set(['/#/assets', '/#/exchanges', '/#/settings?tab=environment'])
    for (const view of ['/#/assets', '/#/exchanges', '/#/settings?tab=appearance', '/#/settings?tab=environment', '/#/settings?tab=about', '/#/fx', '/#/help']) {
      const page = await ctx.page(view, narrow)
      if (view === '/#/assets') {
        // Das Indexkürzel ist das längste Symbol im Bestand: Kürzel und Kurs
        // bleiben daneben je einzeilig.
        const card = page.locator('.icard', { hasText: '^990100-USD-STRD' })
        await card.scrollIntoViewIfNeeded()
        for (const part of ['.icard__symbol', '.icard__price']) {
          const { height } = await card.locator(part).boundingBox()
          check(height < 30, `${part} bricht auf der Indexkarte um (${height} px hoch)`)
        }
        await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
        await ctx.shot(page, 'index-card')
        await page.evaluate(() => window.scrollTo(0, 0))
        // Schmal zeigt die Übersicht Karten; „more“ öffnet die Details.
        await card.getByRole('button', { name: /more/ }).click()
        await settle(page)
        check(await page.locator('.drilldown').count() > 0, 'Details öffnen sich in der schmalen Ansicht nicht')
        await ctx.shot(page, 'assets-details')
        const etf = page.locator('.icard', { hasText: 'EUNL.DE' })
        // Der ETF hat offline keine Kursreihe — die Antwort ist hier gestellt.
        const closes = Array.from({ length: 28 }, (_, index) => ({
          date: `2026-08-${String(index + 1).padStart(2, '0')}`, close: 120 + index / 4, currency: 'EUR',
        }))
        await page.route('**/daily?*', (route) => route.fulfill({ json: closes }))
        await etf.locator('.icard__head').click()
        await settle(page)
        await etf.getByRole('button', { name: 'Max' }).click()
        await settle(page)
        const last = await etf.getByRole('button', { name: 'Max' }).boundingBox()
        check(last.x + last.width <= 390, `Zeitraumknöpfe ragen aus dem Bild: ${JSON.stringify(last)}`)
        await etf.evaluate((element) => element.scrollIntoView())
        await page.waitForTimeout(1200)
        await ctx.shot(page, 'chart')
        await checkEndMark(etf.locator('canvas'), '390 px')
        await checkNoSidewaysScroll(page, 'Kursverlauf')
        for (const [name, entry] of [['Countries', 'Japan'], ['Sectors', 'Technology']]) {
          await pickSection(page, etf, name)
          check((await etf.locator('.weights').innerText()).includes(entry), `${name} fehlen in der schmalen Ansicht`)
          await checkNoSidewaysScroll(page, name)
        }
        await ctx.shot(page, 'assets-weights')
      }
      const refreshAll = page.getByRole('button', { name: 'Refresh all' })
      check(await refreshAll.isVisible() && !await refreshAll.getByText('Refresh all').isVisible(),
        `${view}: schmal bleibt vom Aktualisieren-Knopf nicht genau das benannte Symbol`)
      const button = await refreshAll.boundingBox()
      const icon = await refreshAll.locator('svg').boundingBox()
      const left = icon.x - button.x
      const right = button.x + button.width - icon.x - icon.width
      check(Math.abs(left - right) < 0.5, `${view}: Symbol im Aktualisieren-Knopf sitzt nicht mittig (links ${left} px, rechts ${right} px)`)
      await checkNoSidewaysScroll(page, view)
      const name = view.replace(/[^a-z]+/g, '-').replace(/^-|-$/g, '')
      await ctx.shot(page, name)
      if (hintViews.has(view)) await checkHintsInView(ctx, page, name)
      if (view === '/#/help') {
        await page.locator('.index-help summary').click()
        await checkNoSidewaysScroll(page, 'aufgeklappter Baukasten')
        await page.locator('.index-help summary').scrollIntoViewIfNeeded()
        await ctx.shot(page, 'help-builder')
      }
      await page.context().close()
    }
    await checkHintsOnTap(ctx, { ...narrow, hasTouch: true })
  })

  await way('W20', 'Hilfe zu Indizes', {}, async (ctx) => {
    await ctx.context.grantPermissions(['clipboard-read', 'clipboard-write'])
    const page = await ctx.page('/')
    const clipboard = () => page.evaluate(() => navigator.clipboard.readText())
    await page.locator('.toolbar .ux-hint__trigger').click()
    await settle(page)
    check(page.url().endsWith('#/help'), `Das Fragezeichen am Eingabefeld führt nicht zur Hilfe: ${page.url()}`)
    const builder = page.locator('.index-builder')
    const symbol = builder.locator('.index-builder__symbol')
    check(!await builder.isVisible(), 'Baukasten ist beim Öffnen nicht eingeklappt')
    await page.locator('.index-help__groups').getByRole('button', { name: 'Copy ^990100-USD-STRD', exact: true }).click()
    check(await clipboard() === '^990100-USD-STRD', 'MSCI World lässt sich nicht aus der Liste kopieren')
    await ctx.shot(page, 'start')
    await page.locator('.index-help summary').focus()
    await page.keyboard.press('Enter')
    check(await symbol.innerText() === '^990100-USD-STRD', 'Baukasten beginnt nicht mit dem MSCI World')
    await ctx.shot(page, 'builder')

    // Zusammenklicken: Index aus der Liste, Währung und Variante.
    await builder.locator('.n-select').click()
    await page.locator('.n-base-select-option', { hasText: 'MSCI Europe · 990500' }).click()
    await builder.getByText('EUR', { exact: true }).first().click()
    await builder.getByText('NETR').first().click()
    check(await symbol.innerText() === '^990500-EUR-NETR', `Kürzel falsch zusammengesetzt: ${await symbol.innerText()}`)
    check((await builder.locator('.index-builder__status').innerText()).includes('1998'), 'Beginn der Kursreihe fehlt')
    const copy = builder.getByRole('button', { name: 'Copy ^990500-EUR-NETR', exact: true })
    await copy.focus()
    await page.keyboard.press('Enter')
    await builder.getByText('copied ✓').waitFor({ timeout: 1000 })
    await ctx.shot(page, 'copied')
    check(await clipboard() === '^990500-EUR-NETR', `Zwischenablage: ${await clipboard()}`)

    // Ohne Kurs: Die Seite sagt es und führt zur Kombination mit Reihe.
    await builder.getByText('JPY', { exact: true }).click()
    check((await builder.locator('.index-builder__status').innerText()).includes('cannot be added'), 'Kombination ohne Kurs wird nicht gemeldet')
    await ctx.shot(page, 'no-price')
    await builder.locator('.index-builder__suggestion').first().focus()
    await page.keyboard.press('Enter')
    check(await symbol.innerText() === '^990500-EUR-STRD', 'Vorschlag stellt die Auswahl nicht um')
    await page.keyboard.press('Tab')
    check(await builder.locator('.copy-button button').evaluate((button) => button === document.activeElement),
      'Nach dem Vorschlag führt Tab nicht zum Clipboard-Icon')

    // Eigene Nummer: nur Ziffern, ohne Behauptung über ihre Kurse.
    await builder.locator('.n-select').click()
    await page.keyboard.type('Own')
    await page.locator('.n-base-select-option', { hasText: 'Own MSCI number' }).click()
    check(await symbol.count() === 0, 'Ohne Nummer steht schon ein Kürzel da')
    await builder.getByRole('textbox', { name: 'Own MSCI number' }).pressSequentially('70x5130')
    check(await symbol.innerText() === '^705130-EUR-STRD', `Eigene Nummer: ${await symbol.innerText()}`)
    await ctx.shot(page, 'own-number')

    const dax = page.getByRole('button', { name: 'Copy ^GDAXI', exact: true })
    await dax.scrollIntoViewIfNeeded()
    await dax.click()
    check(await clipboard() === '^GDAXI', 'Kürzel aus der Liste landet nicht in der Zwischenablage')
    await ctx.shot(page, 'others')

    // Zurück und einfügen: Das Kürzel passt unverändert ins Eingabefeld.
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.locator('.index-help').getByRole('link', { name: 'Assets' }).click()
    const input = page.getByPlaceholder('ISIN or symbol')
    await input.focus()
    await page.keyboard.press('ControlOrMeta+V')
    check(await input.inputValue() === '^GDAXI', 'Einfügen ins Eingabefeld klappt nicht')
  })

  // Eine echte zweite Webseite im selben Browser: Nur Chrome setzt `Origin`,
  // `Sec-Fetch-Site` und `Referer` so, wie sie draußen ankommen.
  await way('W23', 'Fremde Webseite', {
    http: [{ status: 403, url: '/backups' }, { status: 403, url: `${FOREIGN_HOST}:` }],
    console: [/frame-ancestors/],
  }, async (ctx) => {
    const target = state.server.base
    const backups = async () => (await api(state.server, '/backups')).body.backups.length
    const before = await backups()
    const foreign = createHttpServer((_request, response) => {
      response.setHeader('Content-Type', 'text/html')
      response.end(`<h1>Fremde Webseite</h1><a href="${target}/">StockInfo</a>
        <img src="${target}/quote?symbol=FREMD.DE"><iframe src="${target}/"></iframe>
        <script>fetch('${target}/backups', { method: 'POST', mode: 'no-cors' })</script>`)
    })
    await new Promise((done) => foreign.listen(0, '127.0.0.1', done))
    try {
      const page = await ctx.context.newPage()
      await page.goto(`http://${FOREIGN_HOST}:${foreign.address().port}/`)
      await settle(page)
      check(await backups() === before, 'fremde Webseite hat eine Sicherung angelegt')
      // Die Antwort auf das Bild gibt Chrome nicht heraus; der Server nennt sie.
      const refused = state.server.lines.join('').split('\n').filter((line) => line.includes('foreign_origin'))
      check(refused.some((line) => line.includes('/quote')), 'GET /quote der fremden Webseite wurde nicht abgewiesen')
      await page.getByRole('link', { name: 'StockInfo' }).click()
      await settle(page)
      check(await page.locator('.instrument-row').count() > 0, 'Link von außen öffnet das Dashboard nicht')
    } finally {
      foreign.close()
    }

    // DNS-Rebinding: derselbe fremde Name, jetzt mit der Adresse von StockInfo.
    const rebound = await (await ctx.browserContext({ locale: 'de-AT' })).newPage()
    await rebound.goto(target.replace('127.0.0.1', FOREIGN_HOST))
    const text = await rebound.locator('body').innerText()
    check(text.includes(FOREIGN_HOST) && text.includes('ALLOWED_HOSTS'), `Ablehnung nennt Name und Einstellung nicht: ${text}`)
    await ctx.shot(rebound, 'unknown-host')
  })

  await way('W19', 'Ausfall', {
    // Während das Backend steht, scheitern Abrufe — genau das ist der Fall.
    console: [/ERR_CONNECTION_REFUSED/, /Failed to fetch/],
  }, async (ctx) => {
    const page = await ctx.page('/')
    const toasts = page.locator('.n-notification')
    const before = await page.locator('.instrument-row').count()
    await stopServer(state.server)
    await page.getByRole('button', { name: 'Refresh all' }).click()
    await toasts.first().waitFor({ timeout: 5000 })
    await page.waitForTimeout(1500)
    const shown = await toasts.allInnerTexts()
    check(shown.length === 1 && shown[0].includes('StockInfo is not responding'),
      `Ausfall steht nicht genau einmal da: ${JSON.stringify(shown)}`)
    check((await page.locator('.ux-statusbar').innerText()).includes('Offline'), 'Statuszeile meldet den Ausfall nicht')
    await ctx.shot(page, 'outage')
    await page.getByRole('button', { name: 'Check again' }).click()
    check(await page.getByRole('progressbar', { name: 'Loading data' }).isVisible(), '„Check again“ zeigt nicht, dass geprüft wird')
    await page.waitForTimeout(1500)
    check(await toasts.count() === 1, 'Meldung bleibt nach vergeblicher Prüfung nicht genau einmal stehen')

    await toasts.locator('.n-base-close').click()
    await page.waitForTimeout(600)
    check(await toasts.count() === 0, 'Ausfallmeldung lässt sich nicht schließen')
    await page.getByRole('button', { name: 'Refresh all' }).click()
    await toasts.first().waitFor({ timeout: 5000 }).catch(() => check(false, 'gescheiterte Aktion bleibt nach dem Schließen der Meldung stumm'))
    await page.waitForTimeout(1000)
    // Bei noch offener Meldung bleibt es trotz neuer Aktion bei einer.
    await page.getByRole('button', { name: 'Refresh all' }).click()
    await page.waitForTimeout(1500)
    check(await toasts.count() === 1, `nach einer weiteren Aktion stehen ${await toasts.count()} Meldungen da`)

    // Ohne weiteren Klick: Die Abfrage läuft alle 15 s.
    const reloaded = page.waitForResponse((response) => response.url().endsWith('/instruments') && response.ok(), { timeout: 40000 })
      .catch(() => null)
    state.server = await startServer(state.dataDir, dist, Number(new URL(state.server.base).port))
    check(await reloaded, 'Übersicht lädt nach der Erholung nicht neu')
    await settle(page)
    check(await toasts.count() === 0, `nach der Erholung steht noch: ${JSON.stringify(await toasts.allInnerTexts())}`)
    check(await page.locator('.instrument-row').count() === before, 'Übersicht ist nach der Erholung nicht vollständig')
    check((await page.locator('.ux-statusbar').innerText()).includes('Online'), 'Statuszeile meldet die Erholung nicht')
    await ctx.shot(page, 'recovered')

    // Verborgener Tab: länger als ein Takt keine Prüfung, beim Zeigen sofort.
    let healthRequests = 0
    page.on('request', (request) => { if (request.url().endsWith('/health')) healthRequests += 1 })
    const setVisibility = (value) => page.evaluate((visibility) => {
      Object.defineProperty(document, 'visibilityState', { value: visibility, configurable: true })
      document.dispatchEvent(new Event('visibilitychange'))
    }, value)
    await setVisibility('hidden')
    await page.waitForTimeout(17000)
    check(healthRequests === 0, `verborgener Tab fragt weiter: ${healthRequests} Prüfungen`)
    await setVisibility('visible')
    await page.waitForTimeout(1000)
    check(healthRequests === 1, `beim Zeigen des Tabs liefen ${healthRequests} Prüfungen statt einer`)
  })

  // Nur mit DB_COPY und EXPECTED aus `scripts/compare_database_versions.py`
  // (T-97): eine Kopie des Arbeitsbestands, Erwartungen aus den Antworten des
  // alten Stands vor der SQL-Umstellung — nicht aus YAML, nicht aus dieser
  // Instanz. Geprüft vor und nach einem Neustart auf derselben Kopie.
  if (process.env.DB_COPY && process.env.EXPECTED) {
    await way('W17', 'Arbeitsbestand', {}, async (ctx) => {
      const expected = JSON.parse(readFileSync(process.env.EXPECTED, 'utf8'))
      const keys = Object.keys(expected)
      check(keys.length >= 15, `nur ${keys.length} Papiere, verlangt sind mindestens 15`)
      const copyDir = dirname(process.env.DB_COPY)
      const main = state.server
      try {
        for (const round of ['Start', 'Neustart']) {
          // Die großen TTL-Werte setzt das Vergleichsskript in der Umgebung.
          state.server = await startServer(copyDir, dist)
          await checkStoredAssets(ctx, expected, round)
          await stopServer(state.server)
        }
      } finally {
        if (state.server !== main) await stopServer(state.server)
        state.server = main
      }
    })
  }

  // Nur mit ONLINE=1 und nicht Teil des Bestehens der Pflichtwege: ein Papier
  // über die echten Online-Quellen (Standardkette ohne `sources.yaml`).
  if (process.env.ONLINE === '1') {
    await way('W18', 'Online-Rauchtest', {}, async (ctx) => {
      const onlineDir = mkdtempSync(join(tmpdir(), 'stockinfo-visual-online-'))
      const online = await startServer(onlineDir, dist)
      const main = state.server
      state.server = online
      try {
        const page = await ctx.page('/')
        await page.getByPlaceholder('ISIN or symbol').fill('IE00B3RBWM25')
        await page.getByRole('button', { name: 'Add', exact: true }).click()
        await page.waitForTimeout(8000)
        await settle(page)
        check(await row(page, 'IE00B3RBWM25').count() === 1, 'Papier über die Online-Quellen nicht aufgenommen')
        const stored = await paper('IE00B3RBWM25')
        check(typeof stored?.latest_price === 'number', 'kein Kurs von den Online-Quellen')
        await ctx.shot(page, 'added')
      } finally {
        state.server = main
        await stopServer(online)
      }
    })
  }
} catch (error) {
  // Ein Fehler außerhalb eines Wegs — etwa Chrome nicht gefunden.
  const failure = `${error.name}: ${String(error.message).split('\n')[0]}`
  results.push({ id: '—', title: 'Ablauf', ok: false, failure, seconds: '0.0', shots: [] })
  console.log(`FAIL Ablauf — ${failure}`)
} finally {
  if (browser) await browser.close()
  await stopServer(state.server)
}

const failed = results.filter((result) => !result.ok)
const lines = [
  `# StockInfo · Browser-Gesamtprüfung ${STAMP}`,
  '',
  `${results.length - failed.length} von ${results.length} Wegen bestanden.`,
  '',
  '| Weg | Titel | Ergebnis | Dauer | Bilder |',
  '|---|---|---|---|---|',
  ...results.map((result) => `| ${result.id} | ${result.title} | ${result.ok ? 'bestanden' : `**nicht bestanden:** ${result.failure}`} | ${result.seconds} s | ${result.shots.map((shot) => `[${shot}](${shot})`).join(' ')} |`),
]
writeFileSync(join(OUT, 'report.md'), lines.join('\n') + '\n')
console.log(`\n${results.length - failed.length}/${results.length} bestanden — ${join(OUT, 'report.md')}`)
if (!existsSync(join(OUT, 'report.md')) || failed.length > 0) process.exit(1)
