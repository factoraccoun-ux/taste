import { describe, expect, it } from 'vitest'
import { breedChild, createRanker, distance, EXPLORE_RATE, nearestTo, solve, type RankerName } from './rankers'
import { makeRng, gauss } from './rng'
import { AXES, type Features, type Item, type Ranker, type Signal } from './types'

const TYPES = ['mug', 'lamp', 'chair', 'ring']
const STUDIOS = ['halde', 'nocturne', 'lido', 'brut_office']

function catalogue(n = 600, seed = 3): Item[] {
  const r = makeRng(seed)
  // studios differ (as real ones do): each has its own centre on every axis
  const centres = STUDIOS.map(() => Object.fromEntries(AXES.map((a) => [a, 0.2 + 0.6 * r()])) as Features)
  return Array.from({ length: n }, (_, k) => {
    const c = centres[(k >> 2) % 4]
    const f = Object.fromEntries(AXES.map((a) => [a, Math.min(1, Math.max(0, c[a] + 0.25 * (r() - 0.5) * 2))])) as Features
    return { id: `i${k}`, type: TYPES[k % 4], studio: STUDIOS[(k >> 2) % 4], name: `item ${k}`, features: f, materials: [k % 3 ? 'oak' : 'brass_aged'] }
  })
}

/** A simple simulated person who lingers on heavy, soft things. */
function react(item: Item, r: () => number, t: number): Signal {
  const u = 2 * (item.features.weight - 0.5) + 2 * (item.features.softness - 0.5) + 0.4 * gauss(r)
  if (u < -0.6) return { itemId: item.id, dwellMs: 300, skipped: true, t }
  return { itemId: item.id, dwellMs: 1500 * Math.exp(1.2 * u), zoomed: u > 1, t }
}

function session(name: RankerName, n: number, seed = 1, items = catalogue()): { ranker: Ranker; shown: Item[]; reasons: string[] } {
  const ranker = createRanker(name)
  const rng = makeRng(seed)
  const person = makeRng(seed + 1000)
  const seen = new Set<string>()
  const shown: Item[] = []
  const reasons: string[] = []
  for (let k = 0; k < n; k++) {
    const { item, reason } = ranker.next(items, seen, rng)
    seen.add(item.id)
    shown.push(item)
    reasons.push(reason)
    ranker.observe(item, react(item, person, k * 2000))
  }
  return { ranker, shown, reasons }
}

const meanOf = (xs: Item[], a: 'weight' | 'softness') => xs.reduce((s, i) => s + i.features[a], 0) / xs.length

describe.each(['drift', 'bandit', 'breed'] as RankerName[])('%s ranker', (name) => {
  it('is deterministic given the seed', () => {
    const a = session(name, 60, 5).shown.map((i) => i.id)
    const b = session(name, 60, 5).shown.map((i) => i.id)
    expect(a).toEqual(b)
  })

  it('never shows an item twice', () => {
    const ids = session(name, 150).shown.map((i) => i.id)
    expect(new Set(ids).size).toBe(ids.length)
  })

  it('leaves room for surprise: about one in eight is exploration', () => {
    let explore = 0
    let total = 0
    for (const seed of [1, 2, 3, 4]) {
      const { reasons } = session(name, 200, seed)
      explore += reasons.slice(10).filter((r) => r === 'explore').length
      total += reasons.length - 10
    }
    const rate = explore / total
    expect(rate).toBeGreaterThan(EXPLORE_RATE * 0.6)
    expect(rate).toBeLessThan(EXPLORE_RATE * 1.6)
  })

  it('learns: later picks lean towards what held attention', () => {
    const items = catalogue()
    const base = meanOf(items, 'weight') + meanOf(items, 'softness')
    let late = 0
    for (const seed of [1, 2, 3]) {
      const { shown } = session(name, 150, seed, items)
      late += meanOf(shown.slice(-50), 'weight') + meanOf(shown.slice(-50), 'softness')
    }
    expect(late / 3).toBeGreaterThan(base + 0.15)
  })

  it('snapshot leans the right way on the axes that matter', () => {
    const snap = session(name, 150).ranker.snapshot()
    expect(snap.lean.weight).toBeGreaterThan(0.1)
    expect(snap.lean.softness).toBeGreaterThan(0.1)
    expect(snap.signals).toBe(150)
  })

  it('a correction flips the lean and changes what it serves', () => {
    const items = catalogue()
    const { ranker } = session(name, 120, 2, items)
    expect(ranker.snapshot().lean.weight).toBeGreaterThan(0)
    ranker.correct({ kind: 'axis', axis: 'weight', sign: 1 })
    const snap = ranker.snapshot()
    expect(snap.lean.weight).toBeLessThan(0)
    expect(snap.corrected.weight).toBe(1)
    // the next picks (no new signals) are lighter than what it was serving
    const rng = makeRng(9)
    const seen = new Set<string>()
    const next: Item[] = []
    for (let k = 0; k < 30; k++) {
      const p = ranker.next(items, seen, rng)
      seen.add(p.item.id)
      if (p.reason === 'taste') next.push(p.item)
    }
    expect(meanOf(next, 'weight')).toBeLessThan(0.62)
  })
})

describe('breeding', () => {
  const items = catalogue(50)
  it('children stay in range and near their parents', () => {
    const r = makeRng(1)
    for (let k = 0; k < 200; k++) {
      const a = items[k % 50]
      const b = items[(k * 7 + 3) % 50]
      const c = breedChild(a, b, r, TYPES, STUDIOS)
      for (const ax of AXES) {
        expect(c.features[ax]).toBeGreaterThanOrEqual(0)
        expect(c.features[ax]).toBeLessThanOrEqual(1)
      }
      expect(distance(c.features, a.features) + distance(c.features, b.features)).toBeLessThan(distance(a.features, b.features) * 1.6 + 0.8)
      expect(c.parents).toEqual([a.id, b.id])
    }
  })

  it('nearestTo serves the closest item of the child type', () => {
    const target = items[17]
    const got = nearestTo({ features: target.features, type: target.type, studio: target.studio, parents: ['x', 'y'] }, items)
    expect(got.id).toBe(target.id)
  })
})

describe('solve', () => {
  it('solves a small system', () => {
    const x = solve([[4, 1], [1, 3]], [1, 2])
    expect(4 * x[0] + x[1]).toBeCloseTo(1, 9)
    expect(x[0] + 3 * x[1]).toBeCloseTo(2, 9)
  })
})
