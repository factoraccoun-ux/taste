/**
 * The feed's picker: wraps the taste model (src/taste) so the feed doesn't care which
 * ranker runs. Live bred items (from the server) are served first when they arrive.
 */
import type { CatItem } from '../catalogue'
import type { SignalRec } from '../store'
import { makeRanker, type RankerLike } from './ranker-adapter'

export interface Pick {
  item: CatItem
  reason: 'taste' | 'explore' | 'bred' | 'start'
}

export class Picker {
  private ranker: RankerLike
  private pool: CatItem[]
  private seen = new Set<string>()
  private bred: CatItem[] = []
  private rng: () => number
  private opening: CatItem[]

  constructor(pool: CatItem[], seed: number, opening: CatItem[] = []) {
    this.pool = pool
    this.rng = rngFrom(seed)
    this.ranker = makeRanker()
    this.opening = opening.slice()
  }

  get name(): string {
    return this.ranker.name
  }

  markSeen(ids: Iterable<string>): void {
    for (const id of ids) this.seen.add(id)
  }

  addPool(items: CatItem[], bred = false): void {
    for (const it of items) {
      if (this.pool.some((p) => p.id === it.id)) continue
      this.pool.push(it)
      if (bred) this.bred.push(it)
    }
  }

  observe(item: CatItem, s: SignalRec): void {
    this.ranker.observe(item, s)
  }

  next(): Pick {
    while (this.opening.length) {
      const it = this.opening.shift()!
      if (!this.seen.has(it.id)) {
        this.seen.add(it.id)
        return { item: it, reason: 'start' }
      }
    }
    const b = this.bred.findIndex((x) => !this.seen.has(x.id))
    if (b >= 0) {
      const it = this.bred.splice(b, 1)[0]
      this.seen.add(it.id)
      return { item: it, reason: 'bred' }
    }
    if (this.seen.size >= this.pool.length) this.seen.clear() // endless: start over
    const r = this.ranker.next(this.pool, this.seen, this.rng)
    this.seen.add(r.item.id)
    return { item: r.item as CatItem, reason: r.reason }
  }

  snapshot() {
    return this.ranker.snapshot()
  }

  correct(c: import('../taste').Correction): void {
    this.ranker.correct(c)
  }
}

export function rngFrom(seed: number): () => number {
  let s = seed >>> 0
  return () => {
    s = (s + 0x6d2b79f5) | 0
    let t = Math.imul(s ^ (s >>> 15), 1 | s)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
