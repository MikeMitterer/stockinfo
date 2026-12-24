import { describe, expect, it } from 'vitest'

import { periodChangePct } from '../../src/utils/changePct'

describe('periodChangePct', () => {
  it('nimmt ersten und letzten Punkt der Serie', () => {
    expect(periodChangePct([{ y: 200 }, { y: 210 }, { y: 250 }])).toBeCloseTo(25)
  })

  it('gibt null bei weniger als zwei Punkten', () => {
    expect(periodChangePct([])).toBeNull()
    expect(periodChangePct([{ y: 100 }])).toBeNull()
  })

  it('gibt null, wenn der Anfangskurs keine Basis ist', () => {
    expect(periodChangePct([{ y: 0 }, { y: 10 }])).toBeNull()
  })
})
