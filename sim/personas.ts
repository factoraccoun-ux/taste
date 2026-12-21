/**
 * Simulated people. Each has a hidden taste the rankers never see:
 *   utility(item) = sum_a linear[a] * (f_a - 0.5)
 *                 - sum_a w * 4 * (f_a - target)^2        (ideal points: "warm, but not too warm")
 *                 + types[type] + max material bonus
 *                 + idiosyncrasy(item)                     (fixed per person and item: taste nobody can model)
 * Their behaviour comes from that utility through a noisy dwell model (see `react`).
 * "Loves" = the items in that person's top 5% of utility.
 *
 * These are simulated people, not real ones. The personas were written before any ranker
 * was tuned and are not adjusted to flatter one.
 */
import { AXES, type Axis, type Item, type Rng, type Signal } from '../web/src/taste/types'
import { gauss, hashSeed, makeRng, pick } from '../web/src/taste/rng'
import { materialWord } from '../web/src/taste/stats'

export interface Persona {
  id: string
  label: string
  linear: Partial<Record<Axis, number>>
  ideal?: Partial<Record<Axis, [target: number, weight: number]>>
  types?: Record<string, number>
  /** Bonus by material word ("brass", "gold"). */
  materials?: Record<string, number>
  /** Std of the per-item idiosyncratic term. */
  idio: number
  random?: boolean
}

export const PERSONAS: Persona[] = [
  {
    id: 'heavy_soft',
    label: 'Heavy things that look soft',
    linear: { weight: 1.6, softness: 1.6, vivid: -0.6, ornament: -0.5 },
    types: { chair: 0.3, mug: 0.3 },
    idio: 0.15,
  },
  {
    id: 'night_jeweller',
    label: 'Dark, glossy, precious',
    linear: { precious: 1.8, shine: 1.2, light: -1.2 },
    types: { ring: 0.4, watch: 0.4, sneaker: -0.4, cap: -0.4 },
    materials: { gold: 0.3 },
    idio: 0.15,
  },
  {
    id: 'workshop',
    label: 'Old, handmade, warm, muted',
    linear: { organic: 1.8, era: -1.2, warmth: 1.0 },
    ideal: { vivid: [0.15, 1.0] },
    types: { mug: 0.3, chair: 0.2 },
    idio: 0.15,
  },
  {
    id: 'instrument',
    label: 'Futuristic, machined, sharp, detailed',
    linear: { era: 1.6, organic: -1.6, softness: -0.8, ornament: 0.6 },
    types: { watch: 0.4, sneaker: 0.3, cap: 0.2 },
    idio: 0.15,
  },
  {
    id: 'pop',
    label: 'Loud colour, pale, rounded',
    linear: { vivid: 2.0, light: 0.8, softness: 0.8 },
    types: { sunglasses: 0.3, lamp: 0.3 },
    idio: 0.15,
  },
  {
    id: 'pale_minimal',
    label: 'Pale, light, plain, neutral warmth',
    linear: { light: 1.4, weight: -1.4, ornament: -1.2 },
    ideal: { warmth: [0.55, 1.5] },
    types: { lamp: 0.3, chair: 0.2, handbag: -0.3 },
    idio: 0.15,
  },
  {
    id: 'brass_warm',
    label: 'Warm, never loud, stops for brass',
    linear: { warmth: 1.2, shine: 0.6 },
    ideal: { vivid: [0.3, 1.2] },
    materials: { brass: 0.5 },
    idio: 0.15,
  },
]

export function randomPersona(seed: number, k: number, types: string[]): Persona {
  const rng = makeRng(hashSeed('random-persona', seed, k))
  const linear: Partial<Record<Axis, number>> = {}
  const strong = new Set<Axis>()
  while (strong.size < 3) strong.add(pick(rng, AXES))
  for (const a of AXES) linear[a] = strong.has(a) ? 1.5 * gauss(rng) : 0.3 * gauss(rng)
  const tp: Record<string, number> = {}
  for (let i = 0; i < 3; i++) tp[pick(rng, types)] = 0.25 * gauss(rng)
  return { id: `random_${seed}_${k}`, label: 'Random', linear, types: tp, idio: 0.15, random: true }
}

/** Hidden utility of every catalogue item for one person, standardised (z-scores). */
export function utilities(p: Persona, items: readonly Item[], seed: number): Map<string, number> {
  const raw = items.map((it) => {
    let u = 0
    for (const a of AXES) {
      const w = p.linear[a]
      if (w) u += w * (it.features[a] - 0.5)
      const id = p.ideal?.[a]
      if (id) u -= id[1] * 4 * (it.features[a] - id[0]) ** 2
    }
    u += p.types?.[it.type] ?? 0
    if (p.materials && it.materials?.length) {
      let best = 0
      for (const m of it.materials) best = Math.max(best, p.materials[materialWord(m)] ?? 0)
      u += best
    }
    u += p.idio * gauss(makeRng(hashSeed(p.id, seed, it.id)))
    return u
  })
  const mean = raw.reduce((a, b) => a + b, 0) / raw.length
  const sd = Math.sqrt(raw.reduce((a, b) => a + (b - mean) ** 2, 0) / raw.length) || 1
  const out = new Map<string, number>()
  items.forEach((it, i) => out.set(it.id, (raw[i] - mean) / sd))
  return out
}

/** Ids of the items in the person's top 5% of utility. */
export function loves(util: Map<string, number>, share = 0.05): Set<string> {
  const sorted = [...util.entries()].sort((a, b) => b[1] - a[1])
  return new Set(sorted.slice(0, Math.max(1, Math.round(sorted.length * share))).map(([id]) => id))
}

export const DWELL = {
  VIEW_NOISE: 0.6, //    mood of the moment, distraction
  SKIP_BELOW: -0.6, //   attention below this may be flicked past ...
  SKIP_P: 0.7, //        ... with this probability
  BASE_MS: 1500,
  SLOPE: 0.75, //        dwell = BASE * exp(SLOPE * attention) * lognormal noise
  ZOOM_ABOVE: 1.2,
  ZOOM_P: 0.5,
  RETURN_ABOVE: 1.7,
  RETURN_P: 0.35,
  IDLE_P: 0.01, //       phone put down mid-item
}

/** How a simulated person reacts to one item, given its hidden utility z. */
export function react(itemId: string, z: number, rng: Rng, t: number): Signal {
  const D = DWELL
  const a = z + D.VIEW_NOISE * gauss(rng)
  if (rng() < D.IDLE_P) return { itemId, dwellMs: 90000, t }
  if (a < D.SKIP_BELOW && rng() < D.SKIP_P) return { itemId, dwellMs: 200 + 400 * rng(), skipped: true, t }
  const dwellMs = Math.min(30000, D.BASE_MS * Math.exp(D.SLOPE * a + 0.3 * gauss(rng)))
  const zoomed = a > D.ZOOM_ABOVE && rng() < D.ZOOM_P
  const returned = a > D.RETURN_ABOVE && rng() < D.RETURN_P
  return { itemId, dwellMs, zoomed, returned, t }
}
