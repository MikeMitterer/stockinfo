import { beforeEach, describe, expect, it } from 'vitest'

import { i18n } from '../../src/i18n'
import { groupInstruments } from '../../src/utils/instrumentGroups'
import { makeInstrument } from '../fixtures/instrument'

const items = ['','warrant', 'index', 'etf', 'stock', 'etf'].map((type, index) =>
  makeInstrument({ symbol: `S${index}`, type }))

const typesOf = (direction: 'asc' | 'desc' | null) =>
  groupInstruments(items, direction).map((group) => group.type)

describe('groupInstruments', () => {
  beforeEach(() => {
    i18n.global.locale.value = 'de'
  })

  it('stellt Gattungen eines Plugins hinter die bekannten, Papiere ohne Gattung ans Ende', () => {
    expect(typesOf(null)).toEqual(['stock', 'etf', 'index', 'warrant', null])
  })

  it('lässt die Reihenfolge innerhalb einer Gruppe stehen', () => {
    const etfs = groupInstruments(items).find((group) => group.type === 'etf')
    expect(etfs?.items.map((item) => item.symbol)).toEqual(['S3', 'S5'])
  })

  it('ordnet die Gruppen nach Typ, Papiere ohne Gattung bleiben in beiden Richtungen hinten', () => {
    expect(typesOf('asc')).toEqual(['stock', 'etf', 'index', 'warrant', null])
    expect(typesOf('desc')).toEqual(['warrant', 'index', 'etf', 'stock', null])
  })
})
