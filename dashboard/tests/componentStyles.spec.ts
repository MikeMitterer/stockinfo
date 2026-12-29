/**
 * Wächter: kein eigenes CSS auf einer Naive-Komponente.
 *
 * Der Anlass ist eine Reihe von Fehlern, die alle gleich aussahen und einzeln
 * gemeldet werden mussten: Knöpfe im Lösch-Dialog zu groß, das ✕ in der
 * Kartenansicht nicht rot, der Richtungsknopf höher als die Auswahl daneben.
 * Dieselbe Ursache jedes Mal — eine `class` an einem `N…`-Element, dazu eine
 * scoped-Regel, die Fläche, Farbe oder Größe setzt. Das addiert sich zu dem,
 * was die Bibliothek ohnehin mitbringt, und macht aus einem Knopf zwei Sorten.
 *
 * **Es gibt eine Sorte Knopf.** Wer die Größe ändern will, nimmt `size`; wer
 * die Bedeutung ändern will, `type`. Was bleibt und hier erlaubt ist: wo ein
 * Element sitzt und wie breit es sein darf (`flex`, `width`, `gap`,
 * `align-*`) — Layout ist Sache der Seite, nicht der Komponente.
 */

import { readdirSync, readFileSync } from 'node:fs'
import { join, relative, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

import { compileString } from 'sass'
import { describe, expect, it } from 'vitest'
import { parse, type SFCStyleBlock } from 'vue/compiler-sfc'

const SRC = resolve(process.cwd(), 'src')

/** Was eine Komponentenbibliothek selbst mitbringt — hier also tabu. */
const COMPONENT_PROPERTIES = [
  'background',
  'border',
  'border-radius',
  'padding',
  'color',
  'font-size',
  'font-weight',
  'min-height',
  'min-width',
  'height',
  'box-shadow',
  'margin',
]

/** Alle `.vue`-Dateien unter `src/`, rekursiv. */
function vueFiles(dir: string = SRC): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name)
    if (entry.isDirectory()) return vueFiles(path)
    return entry.name.endsWith('.vue') ? [path] : []
  })
}

interface StyleOverride {
  file: string
  className: string
  properties: string[]
}

const SHARED_STYLES = resolve(process.cwd(), 'node_modules/@mmit/ux-foundation/src/styles/_shared.scss')

/**
 * Das fertige CSS einer Komponente.
 *
 * Übersetzt statt im Quelltext gesucht: `&__alert {` und ein Mixin nennen die
 * Klasse oder die Eigenschaft nicht, das Ergebnis schon.
 */
function compiledStyles(styles: SFCStyleBlock[], path: string): string {
  return styles
    .map((style) =>
      compileString(`@use "@mmit/ux-foundation/styles/shared" as *;\n${style.content}`, {
        url: pathToFileURL(path),
        importers: [{
          findFileUrl: (url) =>
            url === '@mmit/ux-foundation/styles/shared' ? pathToFileURL(SHARED_STYLES) : null,
        }],
      }).css.replace(/\/\*.*?\*\//gs, ''),
    )
    .join('\n')
}

/** Was der Wächter vom Syntaxbaum des Templates braucht; `:class` heißt dort `bind`. */
interface TemplateNode {
  tag?: string
  props?: { name: string; value?: { content: string } }[]
  children?: TemplateNode[]
}

/** Feste Klassennamen an `N…`-Elementen. */
function naiveClassNames({ tag = '', props = [], children = [] }: TemplateNode): string[] {
  const own = /^N[A-Z]/.test(tag) ? props.filter((prop) => prop.name === 'class') : []
  return [
    ...own.flatMap((prop) => prop.value?.content.split(/\s+/) ?? []),
    ...children.flatMap(naiveClassNames),
  ]
}

/** Sucht Klassen, die an einer Naive-Komponente hängen und eigenes CSS tragen. */
function findOverrides(source: string, file: string): StyleOverride[] {
  const { template, styles } = parse(source).descriptor
  const classNames = new Set(template?.ast ? naiveClassNames(template.ast as TemplateNode) : [])
  if (classNames.size === 0) return []
  const rules = [...compiledStyles(styles, resolve(process.cwd(), file)).matchAll(/([^{}]+)\{([^{}]*)\}/g)]

  const findings: StyleOverride[] = []
  for (const className of classNames) {
    // Der letzte Teil des Selektors ist das Element, für das die Regel gilt.
    const target = new RegExp(`\\.${className}(?![\\w-])[^\\s>+~]*$`)
    for (const [, selectors = '', block = ''] of rules) {
      if (!selectors.split(',').some((selector) => target.test(selector.trim()))) continue
      const properties = COMPONENT_PROPERTIES.filter((name) => {
        const declarations = block.matchAll(new RegExp(`(?<![\\w-])${name}\\s*:\\s*([^;}]+)`, 'g'))
        // Null erlaubt einem Flex-Element zu schrumpfen; feste Mindestbreiten bleiben verboten.
        return [...declarations].some((declaration) => name !== 'min-width' || declaration[1]?.trim() !== '0')
      })
      if (properties.length > 0) findings.push({ file, className, properties })
    }
  }
  return findings
}

describe('Layout-Ausnahme für schrumpfende Flex-Elemente', () => {
  it.each([
    ['min-width: 0;', false],
    ['min-width: 12rem;', true],
    ['min-width: 0; min-width: 12rem;', true],
    ['padding: 0;', true],
  ])('%s bleibt korrekt eingeordnet', (declaration, forbidden) => {
    const source = `<template><NSelect class="probe" /></template><style>.probe { ${declaration} }</style>`
    expect(findOverrides(source, 'probe.vue').length > 0).toBe(forbidden)
  })
})

describe('Schreibweisen, die der Wächter kennt', () => {
  it.each([
    ['BEM-Kurzform', '<NAlert class="gate__alert" />', '.gate { &__alert { margin: 1rem; } }', true],
    ['Mixin', '<NAlert class="alert" />', '@mixin tight { padding: 0; } .alert { @include tight; }', true],
    ['Zustand', '<NButton class="save" />', '.save:hover { color: red; }', true],
    ['Pfeil vor der Klasse', '<NButton @click="() => save()" class="save" />', '.save { height: 3rem; }', true],
    ['Klasse am eigenen Element', '<div class="box"><NAlert /></div>', '.box { margin: 1rem; }', false],
    ['Element darin', '<NCard class="card"><p /></NCard>', '.card p { margin: 0; }', false],
    ['Layout', '<NButton class="save" />', '.save { flex: 1; width: 100%; }', false],
  ])('%s', (_, template, style, forbidden) => {
    const source = `<template>${template}</template><style lang="scss">${style}</style>`
    expect(findOverrides(source, 'probe.vue').length > 0).toBe(forbidden)
  })
})

describe('Eigenes CSS auf Naive-Komponenten', () => {
  it('gibt es nicht — Größe über `size`, Bedeutung über `type`', () => {
    const allFindings = vueFiles().flatMap((path) =>
      findOverrides(readFileSync(path, 'utf8'), relative(process.cwd(), path)),
    )

    const report = allFindings
      .map((f) => `${f.file} → .${f.className}: ${f.properties.join(', ')}`)
      .join('\n')

    expect(allFindings, `Eigenes CSS auf einer Naive-Komponente:\n${report}`).toEqual([])
  })

  it('findet überhaupt Komponenten — sonst prüft der Wächter nichts', () => {
    const withNaive = vueFiles().filter((path) => /<N[A-Za-z]+/.test(readFileSync(path, 'utf8')))

    expect(withNaive.length).toBeGreaterThan(8)
  })
})

/** Der Stilblock einer Komponente. */
const styleOf = (path: string): string => readFileSync(path, 'utf8').split('<style')[1] ?? ''

/** Komponenten, deren Stilblock auf das Muster passt. */
const filesWithStyle = (pattern: RegExp): string[] =>
  vueFiles().filter((path) => pattern.test(styleOf(path))).map((path) => relative(SRC, path))

describe('Gemeinsame Stile stehen nur in `styles/`', () => {
  it('Hinweistext: `.hint` aus `base.scss`', () => {
    expect(filesWithStyle(/\.hint\b|__hint\s*\{[^}]*max-width/)).toEqual([])
  })

  it('kleine Beschriftung: `caption-label` aus `_variables.scss`', () => {
    // Der Gruppenkopf ist ein Knopf mit eigener Schrift, keine Beschriftung.
    expect(filesWithStyle(/text-transform:\s*uppercase/)).toEqual(['components/InstrumentGroupHeader.vue'])
  })

  it('Tabelle: `.data-table` aus `base.scss`', () => {
    expect(filesWithStyle(/border-collapse/)).toEqual([])
    const tables = vueFiles().flatMap((path) => readFileSync(path, 'utf8').match(/<table\b[^>]*>/g) ?? [])
    expect(tables.length).toBeGreaterThan(2)
    expect(tables.filter((tag) => !tag.includes('data-table'))).toEqual([])
  })
})
