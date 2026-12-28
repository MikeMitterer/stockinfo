/** Was die Oberfläche aus der Identitätsform eines Index ableitet (T-173). */

import { describe, expect, it } from 'vitest'

import type { Identity } from '../../src/types'
import { acceptsIsin, isinOf, symbolOf } from '../../src/types'

const INDEX: Identity = { kind: 'index', index_symbol: '^990100-USD-STRD' }

describe('Identität eines Index', () => {
  it('hat keine ISIN und bietet auch keine zum Nachtragen an', () => {
    expect(isinOf(INDEX)).toBeNull()
    expect(acceptsIsin(INDEX)).toBe(false)
  })

  it('zeigt sein Kürzel als Symbol', () => {
    expect(symbolOf({ identity: INDEX, symbol: '^990100-USD-STRD' })).toBe('^990100-USD-STRD')
  })
})
