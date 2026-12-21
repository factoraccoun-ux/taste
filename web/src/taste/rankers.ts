import { engagement } from './engagement'
import { gauss, pick } from './rng'
import { TasteStats, uniqueMaterialWords } from './stats'
export { solve } from './stats'
import { AXES, type Axis, type AxisPrefs, type Correction, type Features, type Item, type Pick, type Ranker, type Rng, type Signal } from './types'

/**
 * Three ways to choose the next item, behind one interface.
 *
 *   Drift  content-based: a preference point in feature space that drifts towards what
 *          holds you (and a little past it), plus type/studio/material affinities.
 *   Bandit Thompson sampling over type x studio clusters, with type and studio priors.
 *   Breed  evolutionary: an elite of the most-engaged items breeds child targets
 *          (crossover + mutation); the catalogue item nearest each child is served.
 *          In the app the server renders bred children live; nearest-item stands in.
 *
 * All three leave room for surprise: about 1 in 8 picks (EXPLORE_RATE) comes from outside
 * what the model currently likes (reason 'explore'). Deterministic given the rng.
 */

export const EXPLORE_RATE = 1 / 8
/** Picks before the model has enough to go on; these are diverse, reason 'explore'. */
export const COLD_START = 4

export function clusterOf(i: Item): string {
  return keysOf(i).cluster
}

export function distance(a: Features, b: Features): number {
  let s = 0
  for (const k of AXES) {
    const d = a[k] - b[k]
    s += d * d
  }
  return Math.sqrt(s)
}

const clamp01 = (x: number): number => (x < 0 ? 0 : x > 1 ? 1 : x)

abstract class BaseRanker implements Ranker {
  abstract readonly name: string
  readonly stats = new TasteStats()
  protected recent: string[] = []
  protected recentTypes: string[] = []

  observe(item: Item, signal: Signal): void {
    const y = engagement(signal)
    this.stats.observe(item, y)
    this.learn(item, y)
  }

  next(pool: readonly Item[], seen: ReadonlySet<string>, rng: Rng): Pick {
    const unseen = pool.filter((i) => !seen.has(i.id))
    if (unseen.length === 0) throw new Error('taste: nothing left to show')
    let out: Pick
    if (this.stats.n < COLD_START) out = { item: this.coldPick(unseen, rng), reason: 'explore' }
    else if (rng() < EXPLORE_RATE) out = { item: this.explore(unseen, rng), reason: 'explore' }
    else out = { item: this.choose(unseen, rng), reason: 'taste' }
    this.recent.push(clusterOf(out.item))
    this.recentTypes.push(out.item.type)
    if (this.recent.length > 30) this.recent.shift()
    if (this.recentTypes.length > 30) this.recentTypes.shift()
    return out
  }

  snapshot(): AxisPrefs {
    return this.stats.snapshot()
  }

  protected hasCorrections = false

  correct(c: Correction): void {
    this.hasCorrections = true
    this.stats.correct(c)
    this.onCorrect(c)
  }

  protected onCorrect(_c: Correction): void {}
  protected abstract learn(item: Item, y: number): void
  protected abstract choose(unseen: Item[], rng: Rng): Item
  /** How much the model thinks the person likes an item (any scale; higher = more). */
  protected abstract modelScore(item: Item): number

  /** Before there is evidence: a different type each time. */
  protected coldPick(unseen: Item[], rng: Rng): Item {
    const fresh = unseen.filter((i) => !this.recentTypes.includes(i.type))
    return pick(rng, fresh.length ? fresh : unseen)
  }

  /**
   * Surprise: something from outside what the model likes. Drop the top 40% by model
   * score, prefer a type x studio not shown in the last 30 picks, then take one at random.
   */
  protected explore(unseen: Item[], rng: Rng): Item {
    const scored = unseen.map((i) => ({ i, s: this.modelScore(i) })).sort((a, b) => b.s - a.s)
    const outside = scored.slice(Math.floor(scored.length * 0.4)).map((x) => x.i)
    const fresh = outside.filter((i) => !this.recent.includes(clusterOf(i)))
    return pick(rng, fresh.length ? fresh : outside.length ? outside : unseen)
  }

  /** Same type x studio as recent picks reads as "stuck": a small, fading penalty. */
  protected repeatPenalty(item: Item, window = 8): number {
    const c = clusterOf(item)
    let p = 0
    const n = this.recent.length
    for (let k = 1; k <= Math.min(window, n); k++) {
      if (this.recent[n - k] === c) p += 1 / k
      else if (this.recentTypes[n - k] === item.type) p += 0.3 / k
    }
    return p
  }

  /** Correction pressure: corrected axes push items on the rejected side down. */
  protected correctionPenalty(item: Item): number {
    const snap = this.stats.correctedAxes
    let p = 0
    if (!this.hasCorrections) return 0
    for (const a of AXES) {
      const s = snap[a]
      if (s !== undefined) p += Math.max(0, s * (item.features[a] - this.stats.baseline(a)))
    }
    return p
  }
}

/** Sample among the top few by score, weighted towards the best (keeps a feed from repeating). */
function topK(rng: Rng, scored: { i: Item; s: number }[], k: number): Item {
  scored.sort((a, b) => b.s - a.s)
  const top = scored.slice(0, Math.min(k, scored.length))
  const ws = top.map((_, r) => k - r)
  let t = rng() * ws.reduce((a, b) => a + b, 0)
  for (let r = 0; r < top.length; r++) {
    t -= ws[r]
    if (t <= 0) return top[r].i
  }
  return top[0].i
}

interface ItemKeys {
  cluster: string
  type: string
  studio: string
  mats: string[]
}
const KEYS = new WeakMap<Item, ItemKeys>()
function keysOf(item: Item): ItemKeys {
  let k = KEYS.get(item)
  if (!k) {
    k = { cluster: `${item.type}|${item.studio}`, type: `type:${item.type}`, studio: `studio:${item.studio}`, mats: uniqueMaterialWords(item.materials ?? []).map((m) => `material:${m}`) }
    KEYS.set(item, k)
  }
  return k
}

function cachedAffinity(stats: TasteStats, key: string, cache: Map<string, number>): number {
  let v = cache.get(key)
  if (v === undefined) {
    v = stats.affinity(key)
    cache.set(key, v)
  }
  return v
}

/** Type, studio and material affinities as one score (cached per key until the next signal). */
function affinityScore(stats: TasteStats, item: Item, cache: Map<string, number>): number {
  const k = keysOf(item)
  let s = DRIFT.TYPE_W * cachedAffinity(stats, k.type, cache) + DRIFT.STUDIO_W * cachedAffinity(stats, k.studio, cache)
  if (k.mats.length) {
    let m = 0
    for (const key of k.mats) m += cachedAffinity(stats, key, cache)
    s += (DRIFT.MATERIAL_W * m) / k.mats.length
  }
  return s
}

// ---------------------------------------------------------------- A. Drift

export const DRIFT = {
  MODE: 'hybrid' as 'target' | 'linear' | 'hybrid',
  /** Weight of "stay near what held you" (handles "warm, but not too warm"). */
  NEAR_W: 0.15,
  /** How far past the liked centre the target is pushed (target mode). */
  OVERSHOOT: 0.6,
  IMP_FLOOR: 0.25,
  IMP_GAIN: 3,
  TYPE_W: 0.12,
  STUDIO_W: 0.08,
  MATERIAL_W: 0.05,
  REPEAT_W: 0.04,
  TOP_K: 5,
}

export class DriftRanker extends BaseRanker {
  readonly name = 'drift'
  private theta: number[] | null = null
  private target: Features | null = null
  private liked: Features | null = null
  private imp: Record<Axis, number> | null = null
  private affCache = new Map<string, number>()

  protected learn(): void {
    this.theta = null
    this.target = null
    this.affCache.clear()
  }

  /** The learned preference vector: how much each axis moves engagement. */
  preference(): Record<Axis, number> {
    this.refresh()
    return Object.fromEntries(AXES.map((a, i) => [a, this.theta![i + 1]])) as Record<Axis, number>
  }

  private refresh(): void {
    if (this.theta && this.target && this.imp) return
    this.theta = this.stats.preference()
    const t = {} as Features
    const liked = {} as Features
    const imp = {} as Record<Axis, number>
    for (const a of AXES) {
      const L = (liked[a] = this.stats.liked(a))
      const B = this.stats.baseline(a)
      t[a] = clamp01(L + DRIFT.OVERSHOOT * (L - B))
      imp[a] = DRIFT.IMP_FLOOR + DRIFT.IMP_GAIN * Math.abs(this.stats.lean(a))
    }
    this.target = t
    this.liked = liked
    this.imp = imp
  }

  protected modelScore(item: Item): number {
    this.refresh()
    let s = 0
    const mode = DRIFT.MODE
    const f = item.features
    if (mode !== 'linear') {
      const w = mode === 'target' ? 1 : DRIFT.NEAR_W
      const centre = mode === 'target' ? this.target! : this.liked!
      for (const a of AXES) {
        const d = f[a] - centre[a]
        s -= w * (mode === 'target' ? this.imp![a] : 1) * d * d
      }
    }
    if (mode !== 'target') for (let i = 0; i < AXES.length; i++) s += this.theta![i + 1] * (f[AXES[i]] - 0.5)
    return s + affinityScore(this.stats, item, this.affCache)
  }

  protected choose(unseen: Item[], rng: Rng): Item {
    const scored = unseen.map((i) => ({
      i,
      s: this.modelScore(i) - DRIFT.REPEAT_W * this.repeatPenalty(i) - 0.5 * this.correctionPenalty(i),
    }))
    return topK(rng, scored, DRIFT.TOP_K)
  }

  protected onCorrect(): void {
    this.affCache.clear()
    this.theta = null
    this.target = null
  }
}

// ---------------------------------------------------------------- B. Bandit

export const BANDIT = {
  /** Prior variance of a cluster around its type+studio prediction. */
  TAU2: 0.08,
  /** Observation noise variance of one engagement score. */
  SIGMA2: 0.35,
  /** Pseudo-count shrinking type and studio means towards the overall mean. */
  K: 3,
  DECAY: 0.99,
}

interface Arm {
  w: number
  s: number
}

export class BanditRanker extends BaseRanker {
  readonly name = 'bandit'
  private arms = new Map<string, Arm>()
  private typeArms = new Map<string, Arm>()
  private studioArms = new Map<string, Arm>()
  private all: Arm = { w: 0, s: 0 }
  private axisPenalty: Partial<Record<Axis, number>> = {}
  private clusterMeans = new Map<string, Features>()

  protected learn(item: Item, y: number): void {
    const d = BANDIT.DECAY
    for (const m of [this.arms, this.typeArms, this.studioArms]) for (const a of m.values()) { a.w *= d; a.s *= d }
    this.all.w = this.all.w * d + 1
    this.all.s = this.all.s * d + y
    const add = (m: Map<string, Arm>, k: string) => {
      const a = m.get(k) ?? { w: 0, s: 0 }
      a.w += 1
      a.s += y
      m.set(k, a)
    }
    add(this.arms, clusterOf(item))
    add(this.typeArms, item.type)
    add(this.studioArms, item.studio)
  }

  private shrunk(m: Map<string, Arm>, k: string, mu: number): number {
    const a = m.get(k)
    return a ? (a.s + BANDIT.K * mu) / (a.w + BANDIT.K) : mu
  }

  private posterior(type: string, studio: string): { mean: number; sd: number } {
    const mu = this.all.w > 0 ? this.all.s / this.all.w : 0
    const prior = this.shrunk(this.typeArms, type, mu) + this.shrunk(this.studioArms, studio, mu) - mu
    const a = this.arms.get(`${type}|${studio}`) ?? { w: 0, s: 0 }
    const prec = 1 / BANDIT.TAU2 + a.w / BANDIT.SIGMA2
    const mean = (prior / BANDIT.TAU2 + a.s / BANDIT.SIGMA2) / prec
    let pen = 0
    const cm = this.clusterMeans.get(`${type}|${studio}`)
    if (cm) for (const ax of AXES) {
      const s = this.axisPenalty[ax]
      if (s !== undefined) pen += Math.max(0, s * (cm[ax] - this.stats.baseline(ax))) * 2
    }
    return { mean: mean - pen, sd: Math.sqrt(1 / prec) }
  }

  protected modelScore(item: Item): number {
    return this.posterior(item.type, item.studio).mean
  }

  private indexClusters(unseen: Item[]): Map<string, Item[]> {
    const by = new Map<string, Item[]>()
    for (const i of unseen) {
      const c = clusterOf(i)
      const l = by.get(c)
      if (l) l.push(i)
      else by.set(c, [i])
    }
    return by
  }

  protected choose(unseen: Item[], rng: Rng): Item {
    const by = this.indexClusters(unseen)
    let best = ''
    let bestV = -Infinity
    for (const [c, items] of by) {
      const { type, studio } = items[0]
      const p = this.posterior(type, studio)
      const v = p.mean + p.sd * gauss(rng)
      if (v > bestV) {
        bestV = v
        best = c
      }
    }
    return pick(rng, by.get(best)!)
  }

  next(pool: readonly Item[], seen: ReadonlySet<string>, rng: Rng): Pick {
    if (this.clusterMeans.size === 0) this.clusterMeans = clusterCentroids(pool)
    return super.next(pool, seen, rng)
  }

  protected onCorrect(c: Correction): void {
    if (c.kind === 'axis') this.axisPenalty[c.axis] = Math.sign(c.sign) || 1
  }
}

export function clusterCentroids(pool: readonly Item[]): Map<string, Features> {
  const sums = new Map<string, { n: number; f: Features }>()
  for (const i of pool) {
    const c = clusterOf(i)
    const e = sums.get(c) ?? { n: 0, f: Object.fromEntries(AXES.map((a) => [a, 0])) as Features }
    e.n++
    for (const a of AXES) e.f[a] += i.features[a]
    sums.set(c, e)
  }
  const out = new Map<string, Features>()
  for (const [c, e] of sums) out.set(c, Object.fromEntries(AXES.map((a) => [a, e.f[a] / e.n])) as Features)
  return out
}

// ---------------------------------------------------------------- C. Breed

export const BREED = {
  ELITE: 8,
  /** Engagement needed to join the elite. */
  ELITE_MIN: 0.15,
  /** Elite scores fade so old favourites give way. */
  DECAY: 0.985,
  BROOD: 4,
  MUTATION: 0.07,
  TYPE_MUTATION: 0.12,
  STUDIO_MUTATION: 0.15,
  TYPE_MISMATCH: 0.15,
  STUDIO_MISMATCH: 0.06,
}

export interface Child {
  features: Features
  type: string
  studio: string
  parents: [string, string]
}

/** Crossover + mutation in feature space. Pure given the rng. */
export function breedChild(a: Item, b: Item, rng: Rng, types: readonly string[], studios: readonly string[]): Child {
  const f = {} as Features
  for (const ax of AXES) {
    // blend crossover: anywhere between the parents, slightly beyond
    const u = -0.15 + 1.3 * rng()
    f[ax] = clamp01(a.features[ax] + u * (b.features[ax] - a.features[ax]) + BREED.MUTATION * gauss(rng))
  }
  const type = rng() < BREED.TYPE_MUTATION && types.length ? pick(rng, types) : rng() < 0.5 ? a.type : b.type
  const studio = rng() < BREED.STUDIO_MUTATION && studios.length ? pick(rng, studios) : rng() < 0.5 ? a.studio : b.studio
  return { features: f, type, studio, parents: [a.id, b.id] }
}

export class BreedRanker extends BaseRanker {
  readonly name = 'breed'
  elite: { item: Item; score: number }[] = []
  private brood: Child[] = []
  private types: string[] = []
  private studios: string[] = []

  protected learn(item: Item, y: number): void {
    for (const e of this.elite) e.score *= BREED.DECAY
    if (y < BREED.ELITE_MIN) return
    const known = this.elite.find((e) => e.item.id === item.id)
    if (known) known.score = Math.max(known.score, y)
    else this.elite.push({ item, score: y })
    this.elite.sort((p, q) => q.score - p.score)
    if (this.elite.length > BREED.ELITE) this.elite.length = BREED.ELITE
  }

  private parent(rng: Rng): Item {
    // tournament of two
    const p = pick(rng, this.elite)
    const q = pick(rng, this.elite)
    return (p.score >= q.score ? p : q).item
  }

  protected modelScore(item: Item): number {
    if (!this.elite.length) return 0
    let m = Infinity
    for (const e of this.elite) m = Math.min(m, distance(item.features, e.item.features))
    return -m
  }

  protected choose(unseen: Item[], rng: Rng): Item {
    if (!this.types.length) {
      this.types = [...new Set(unseen.map((i) => i.type))]
      this.studios = [...new Set(unseen.map((i) => i.studio))]
    }
    if (this.elite.length === 0) return this.explore(unseen, rng)
    if (this.brood.length === 0) {
      for (let k = 0; k < BREED.BROOD; k++) {
        const a = this.parent(rng)
        const b = this.elite.length > 1 ? this.parent(rng) : a
        this.brood.push(breedChild(a, b, rng, this.types, this.studios))
      }
    }
    const child = this.brood.shift()!
    return nearestTo(child, unseen, (i) => 0.5 * this.correctionPenalty(i))
  }

  protected onCorrect(c: Correction): void {
    this.brood = []
    if (c.kind === 'axis') {
      const s = Math.sign(c.sign) || 1
      const base = this.stats.baseline(c.axis)
      this.elite = this.elite.filter((e) => s * (e.item.features[c.axis] - base) <= 0.05)
    } else {
      this.elite = this.elite.filter((e) => {
        if (c.kind === 'type') return e.item.type !== c.key
        if (c.kind === 'studio') return e.item.studio !== c.key
        return !uniqueMaterialWords(e.item.materials ?? []).includes(c.key)
      })
    }
  }
}

/** The catalogue item closest to a bred child (stand-in for rendering the child live). */
export function nearestTo(child: Child, items: readonly Item[], extra: (i: Item) => number = () => 0): Item {
  let best = items[0]
  let bestD = Infinity
  for (const i of items) {
    const d =
      distance(child.features, i.features) +
      (i.type === child.type ? 0 : BREED.TYPE_MISMATCH) +
      (i.studio === child.studio ? 0 : BREED.STUDIO_MISMATCH) +
      extra(i)
    if (d < bestD) {
      bestD = d
      best = i
    }
  }
  return best
}

// ---------------------------------------------------------------- baseline

/** Not a candidate: a random feed, used as the floor in the simulation. */
export class RandomRanker extends BaseRanker {
  readonly name = 'random'
  protected learn(): void {}
  protected modelScore(): number {
    return 0
  }
  protected choose(unseen: Item[], rng: Rng): Item {
    return pick(rng, unseen)
  }
  next(pool: readonly Item[], seen: ReadonlySet<string>, rng: Rng): Pick {
    const p = super.next(pool, seen, rng)
    return { item: p.item, reason: 'explore' }
  }
}

export type RankerName = 'drift' | 'bandit' | 'breed' | 'random'

export function createRanker(name: RankerName): Ranker & { stats: TasteStats } {
  switch (name) {
    case 'drift':
      return new DriftRanker()
    case 'bandit':
      return new BanditRanker()
    case 'breed':
      return new BreedRanker()
    case 'random':
      return new RandomRanker()
  }
}
