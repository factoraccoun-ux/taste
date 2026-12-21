/** Core simulation: run one ranker against one simulated person, then summarise many runs. */
import { createRanker, clusterOf, distance, type RankerName } from '../web/src/taste/rankers'
import { describe } from '../web/src/taste/profile'
import { hashSeed, makeRng } from '../web/src/taste/rng'
import { AXES, type Axis, type Features, type Item } from '../web/src/taste/types'
import { loves, react, utilities, type Persona } from './personas'

export interface RunResult {
  ranker: RankerName
  persona: string
  random: boolean
  seed: number
  shown: string[]
  explore: boolean[]
  love: boolean[]
  z: number[]
  firstLove: number // 1-based; steps+1 if never
  claims: { axis: Axis; sign: number; hidden: number }[]
  profile: string[]
}

/** Effective hidden direction per axis (linear weight, plus the side an ideal point sits on). */
export function hiddenDirection(p: Persona, a: Axis): number {
  let h = p.linear[a] ?? 0
  const id = p.ideal?.[a]
  if (id) h += id[0] < 0.35 ? -id[1] : id[0] > 0.65 ? id[1] : 0
  return h
}

export function runOne(rankerName: RankerName, persona: Persona, items: readonly Item[], seed: number, steps = 200): RunResult {
  const util = utilities(persona, items, seed)
  const loved = loves(util)
  const ranker = createRanker(rankerName)
  // common random numbers: every ranker sees the same person-noise stream for a given seed
  const rankRng = makeRng(hashSeed('rank', seed, persona.id))
  const personRng = makeRng(hashSeed('person', seed, persona.id))
  const byId = new Map(items.map((i) => [i.id, i]))
  const seen = new Set<string>()
  const out: RunResult = { ranker: rankerName, persona: persona.id, random: !!persona.random, seed, shown: [], explore: [], love: [], z: [], firstLove: steps + 1, claims: [], profile: [] }
  let t = 0
  for (let k = 0; k < steps; k++) {
    const { item, reason } = ranker.next(items, seen, rankRng)
    seen.add(item.id)
    const z = util.get(item.id)!
    const sig = react(item.id, z, personRng, t)
    t += sig.dwellMs
    ranker.observe(byId.get(item.id)!, sig)
    out.shown.push(item.id)
    out.explore.push(reason === 'explore')
    const isLove = loved.has(item.id)
    out.love.push(isLove)
    out.z.push(z)
    if (isLove && out.firstLove > steps) out.firstLove = k + 1
  }
  const snap = ranker.snapshot()
  const prof = describe(snap)
  out.profile = prof.sentences.map((s) => (s.tentative ? `(${s.text})` : s.text))
  for (const s of prof.sentences) {
    if (s.tentative) continue
    for (const c of s.corrections) if (c.kind === 'axis') out.claims.push({ axis: c.axis, sign: c.sign, hidden: hiddenDirection(persona, c.axis) })
  }
  return out
}

// ------------------------------------------------------------------ summary

const mean = (xs: number[]): number => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : NaN)
const median = (xs: number[]): number => {
  const s = [...xs].sort((a, b) => a - b)
  const m = s.length >> 1
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2
}
const share = (xs: boolean[]): number => xs.filter(Boolean).length / Math.max(1, xs.length)

export function meanPairwiseDistance(fs: Features[]): number {
  let s = 0
  let n = 0
  for (let i = 0; i < fs.length; i++)
    for (let j = i + 1; j < fs.length; j++) {
      s += distance(fs[i], fs[j])
      n++
    }
  return n ? s / n : 0
}

function centroid(fs: Features[]): Features {
  const c = Object.fromEntries(AXES.map((a) => [a, 0])) as Features
  for (const f of fs) for (const a of AXES) c[a] += f[a] / fs.length
  return c
}

const jaccard = (a: Set<string>, b: Set<string>): number => {
  let inter = 0
  for (const x of a) if (b.has(x)) inter++
  return inter / (a.size + b.size - inter || 1)
}

export interface RankerSummary {
  ranker: RankerName
  runs: number
  firstLoveMedian: number
  firstLoveMean: number
  foundBy25: number
  foundBy200: number
  loveEarly: number // items 1-50
  loveLate: number // items 151-200
  lovesFound: number // loves shown in all steps (count)
  lovesAvailable: number
  zEarly: number
  zLate: number
  topClusterLast50: number
  topTypeLast50: number
  distinctClustersLast50: number
  diversityLast50: number // mean pairwise distance / catalogue's
  exploreShare: number
  curve: number[] // love rate per 25-item bin
  namedLate: Record<string, number>
  personaCentroidDistance: number
  crossPersonaOverlap: number
  samePersonaOverlap: number
  profileRight: number
  profileWrong: number
  profileUnsupported: number
  profileClaims: number
}

export function summarise(runs: RunResult[], items: readonly Item[], steps: number): RankerSummary[] {
  const byId = new Map(items.map((i) => [i.id, i]))
  const catRng = makeRng(99)
  const sample: Features[] = []
  for (let k = 0; k < 400; k++) sample.push(items[Math.floor(catRng() * items.length)].features)
  const catDiv = meanPairwiseDistance(sample)
  const names = [...new Set(runs.map((r) => r.ranker))]
  const bins = Math.ceil(steps / 25)
  return names.map((name) => {
    const rs = runs.filter((r) => r.ranker === name)
    const last50 = (r: RunResult) => r.shown.slice(-50).map((id) => byId.get(id)!)
    const topShare = (keys: string[]) => {
      const m = new Map<string, number>()
      for (const k of keys) m.set(k, (m.get(k) ?? 0) + 1)
      return Math.max(...m.values()) / keys.length
    }
    const curve: number[] = []
    for (let b = 0; b < bins; b++) curve.push(mean(rs.map((r) => share(r.love.slice(b * 25, b * 25 + 25)))))

    // (c) different people, different feeds: named personas, items 101-200
    const named = rs.filter((r) => !r.random)
    const personas = [...new Set(named.map((r) => r.persona))]
    const cents = personas.map((p) => centroid(named.filter((r) => r.persona === p).flatMap((r) => r.shown.slice(100).map((id) => byId.get(id)!.features))))
    const cd: number[] = []
    for (let i = 0; i < cents.length; i++) for (let j = i + 1; j < cents.length; j++) cd.push(distance(cents[i], cents[j]))
    const seeds = [...new Set(named.map((r) => r.seed))]
    const cross: number[] = []
    const same: number[] = []
    for (const s of seeds) {
      const rr = named.filter((r) => r.seed === s)
      for (let i = 0; i < rr.length; i++) for (let j = i + 1; j < rr.length; j++) cross.push(jaccard(new Set(rr[i].shown.slice(100)), new Set(rr[j].shown.slice(100))))
    }
    for (const p of personas) {
      const rr = named.filter((r) => r.persona === p)
      for (let i = 0; i + 1 < rr.length; i++) same.push(jaccard(new Set(rr[i].shown.slice(100)), new Set(rr[i + 1].shown.slice(100))))
    }
    const namedLate: Record<string, number> = {}
    for (const p of personas) namedLate[p] = mean(named.filter((r) => r.persona === p).map((r) => share(r.love.slice(150))))

    const claims = rs.flatMap((r) => r.claims)
    const right = claims.filter((c) => Math.abs(c.hidden) >= 0.5 && Math.sign(c.hidden) === c.sign).length
    const wrong = claims.filter((c) => Math.abs(c.hidden) >= 0.5 && Math.sign(c.hidden) !== c.sign).length
    return {
      ranker: name,
      runs: rs.length,
      firstLoveMedian: median(rs.map((r) => r.firstLove)),
      firstLoveMean: mean(rs.map((r) => r.firstLove)),
      foundBy25: share(rs.map((r) => r.firstLove <= 25)),
      foundBy200: share(rs.map((r) => r.firstLove <= steps)),
      loveEarly: mean(rs.map((r) => share(r.love.slice(0, 50)))),
      loveLate: mean(rs.map((r) => share(r.love.slice(-50)))),
      lovesFound: mean(rs.map((r) => r.love.filter(Boolean).length)),
      lovesAvailable: Math.max(1, Math.round(items.length * 0.05)),
      zEarly: mean(rs.map((r) => mean(r.z.slice(0, 50)))),
      zLate: mean(rs.map((r) => mean(r.z.slice(-50)))),
      topClusterLast50: mean(rs.map((r) => topShare(last50(r).map(clusterOf)))),
      topTypeLast50: mean(rs.map((r) => topShare(last50(r).map((i) => i.type)))),
      distinctClustersLast50: mean(rs.map((r) => new Set(last50(r).map(clusterOf)).size)),
      diversityLast50: mean(rs.map((r) => meanPairwiseDistance(last50(r).map((i) => i.features)) / catDiv)),
      exploreShare: mean(rs.map((r) => share(r.explore))),
      curve,
      namedLate,
      personaCentroidDistance: mean(cd),
      crossPersonaOverlap: mean(cross),
      samePersonaOverlap: mean(same),
      profileRight: right / Math.max(1, claims.length),
      profileWrong: wrong / Math.max(1, claims.length),
      profileUnsupported: (claims.length - right - wrong) / Math.max(1, claims.length),
      profileClaims: claims.length / Math.max(1, rs.length),
    }
  })
}
