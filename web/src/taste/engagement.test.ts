import { describe, expect, it } from 'vitest'
import { engagement, lingerTerm, ENGAGEMENT } from './engagement'
import { gauss, hashSeed, makeRng } from './rng'

describe('engagement', () => {
  it('a neutral glance scores zero', () => {
    expect(engagement({ dwellMs: ENGAGEMENT.GLANCE_MS })).toBeCloseTo(0, 6)
  })

  it('rises with dwell, on a log scale', () => {
    const xs = [200, 600, 1500, 3000, 6000, 12000].map((d) => engagement({ dwellMs: d }))
    for (let i = 1; i < xs.length; i++) expect(xs[i]).toBeGreaterThan(xs[i - 1])
    expect(lingerTerm(3000) - lingerTerm(1500)).toBeCloseTo(lingerTerm(12000) - lingerTerm(6000), 6)
  })

  it('is bounded to (-1, 1)', () => {
    for (const d of [0, 10, 1e3, 1e5, 1e7])
      for (const flags of [{}, { returned: true, zoomed: true }, { skipped: true }]) {
        const e = engagement({ dwellMs: d, ...flags })
        expect(e).toBeGreaterThan(-1)
        expect(e).toBeLessThan(1)
      }
  })

  it('a skip is negative even after a long dwell', () => {
    expect(engagement({ dwellMs: 600, skipped: true })).toBeLessThan(engagement({ dwellMs: 600 }))
    expect(engagement({ dwellMs: 5000, skipped: true })).toBeLessThan(0)
  })

  it('returning and zooming add to a linger; returning counts most', () => {
    const base = engagement({ dwellMs: 2000 })
    const zoom = engagement({ dwellMs: 2000, zoomed: true })
    const ret = engagement({ dwellMs: 2000, returned: true })
    expect(zoom).toBeGreaterThan(base)
    expect(ret).toBeGreaterThan(zoom)
  })

  it('treats a very long dwell as the phone being put down, not love', () => {
    expect(engagement({ dwellMs: 120000 })).toBeLessThan(engagement({ dwellMs: 15000 }))
    expect(engagement({ dwellMs: 120000 })).toBeGreaterThan(0)
  })
})

describe('rng', () => {
  it('is deterministic and in [0, 1)', () => {
    const a = makeRng(42)
    const b = makeRng(42)
    for (let i = 0; i < 1000; i++) {
      const x = a()
      expect(x).toBe(b())
      expect(x).toBeGreaterThanOrEqual(0)
      expect(x).toBeLessThan(1)
    }
    expect(makeRng(1)()).not.toBe(makeRng(2)())
  })

  it('gauss has roughly zero mean and unit spread', () => {
    const r = makeRng(7)
    const xs = Array.from({ length: 20000 }, () => gauss(r))
    const m = xs.reduce((a, b) => a + b, 0) / xs.length
    const v = xs.reduce((a, b) => a + (b - m) ** 2, 0) / xs.length
    expect(Math.abs(m)).toBeLessThan(0.03)
    expect(Math.abs(v - 1)).toBeLessThan(0.05)
  })

  it('hashSeed separates streams', () => {
    expect(hashSeed('a', 1)).not.toBe(hashSeed('a', 2))
    expect(hashSeed('a', 1)).toBe(hashSeed('a', 1))
  })
})
