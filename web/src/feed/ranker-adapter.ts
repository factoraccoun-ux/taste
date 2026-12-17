/**
 * Adapter between the feed and the taste model (src/taste). The ranker is chosen by
 * `?ranker=drift|bandit|breed` (default from the simulation's recommendation, see docs/SIMULATION.md).
 */
import type { CatItem } from '../catalogue'
import type { SignalRec } from '../store'
import { createRanker, type RankerName, type AxisPrefs, type Correction, type Item } from '../taste'

export const DEFAULT_RANKER: RankerName = 'breed'

export interface RankerLike {
  name: string
  observe(item: CatItem, s: SignalRec): void
  next(pool: CatItem[], seen: Set<string>, rng: () => number): { item: CatItem; reason: 'taste' | 'explore' }
  snapshot(): AxisPrefs
  correct(c: Correction): void
}

export function rankerName(): RankerName {
  const q = new URLSearchParams(globalThis.location?.search ?? '').get('ranker')
  return q === 'drift' || q === 'bandit' || q === 'breed' || q === 'random' ? q : DEFAULT_RANKER
}

export function makeRanker(name: RankerName = rankerName()): RankerLike {
  const r = createRanker(name)
  return {
    name: r.name,
    observe: (item, s) => r.observe(item as unknown as Item, s),
    next: (pool, seen, rng) => {
      const p = r.next(pool as unknown as Item[], seen, rng)
      return { item: p.item as unknown as CatItem, reason: p.reason }
    },
    snapshot: () => r.snapshot(),
    correct: (c) => r.correct(c),
  }
}
