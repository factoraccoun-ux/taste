/**
 * Simulated people. In this prototype the "people who stopped here" are a fixed simulated
 * crowd with hidden tastes — not real users. Every number they produce is labelled SIMULATED
 * on screen. The crowd is deterministic so numbers don't jump between visits.
 */
import { AXES, type CatItem } from './catalogue'

export const CROWD_SIZE = 4000
export const SIMULATED_LABEL = 'Simulated people · prototype'

function mulberry32(seed: number) {
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

interface Person {
  w: number[]
  typeBias: Record<string, number>
  pickiness: number
}

let crowd: Person[] | null = null
const TYPES = ['mug', 'lamp', 'chair', 'sunglasses', 'ring', 'watch', 'handbag', 'cap', 'sneaker']

function people(): Person[] {
  if (crowd) return crowd
  const r = mulberry32(20261217)
  crowd = Array.from({ length: CROWD_SIZE }, () => {
    const w = AXES.map(() => {
      const strong = r() < 0.3
      return (r() * 2 - 1) * (strong ? 1.6 : 0.5)
    })
    const typeBias: Record<string, number> = {}
    for (const t of TYPES) typeBias[t] = (r() * 2 - 1) * 0.6
    return { w, typeBias, pickiness: 0.7 + r() * 0.6 }
  })
  return crowd
}

const memo = new Map<string, number>()

/** How many simulated people would stop on this item. */
export function stoppedCount(item: CatItem): number {
  const hit = memo.get(item.id)
  if (hit !== undefined) return hit
  let n = 0
  const f = AXES.map((a) => (item.features[a] ?? 0.5) - 0.5)
  for (const p of people()) {
    let u = p.typeBias[item.type] ?? 0
    for (let i = 0; i < f.length; i++) u += p.w[i] * f[i]
    u += (item.score - 0.8) * 0.8
    if (u > p.pickiness) n++
  }
  memo.set(item.id, n)
  return n
}

/** Simulated reservations: a share of the people who stopped would put their name down. */
export function wantCount(item: CatItem): number {
  const s = stoppedCount(item)
  const r = mulberry32(hash(item.id))()
  return Math.round(s * (0.62 + 0.3 * r))
}

/** The line: how many reservations a type needs before a maker will produce it (from docs/business/MANUFACTURING.md). */
export const LINE: Record<string, number> = {
  mug: 300, lamp: 150, chair: 60, sunglasses: 300, ring: 50, watch: 300, handbag: 100, cap: 150, sneaker: 600,
}

export function lineFor(item: CatItem): number {
  return LINE[item.type] ?? 200
}

export function crossed(item: CatItem): boolean {
  return wantCount(item) >= lineFor(item)
}

export function hash(s: string): number {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619)
  return h >>> 0
}

export { mulberry32 }
