/**
 * Compare the three rankers with simulated people.
 *
 *   cd web && npm run sim                                  # synthetic or web/public/catalogue.json
 *   cd web && npm run sim -- --catalogue ../path/to.json   # the real collection
 *   options: --seeds 24 --random 4 --steps 200 --quick (prints only, writes nothing)
 */
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { RankerName } from '../web/src/taste/rankers'
import { loadCatalogue, TYPES } from './catalogue'
import { PERSONAS, randomPersona } from './personas'
import { runOne, summarise, type RunResult } from './simulate'
import { writeReport } from './report'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')

function arg(name: string, def: string | null): string | null {
  const i = process.argv.indexOf(`--${name}`)
  return i >= 0 && process.argv[i + 1] ? process.argv[i + 1] : def
}

const seeds = Number(arg('seeds', '24'))
const randomPer = Number(arg('random', '4'))
const steps = Number(arg('steps', '200'))
const quick = process.argv.includes('--quick')
const catPath = arg('catalogue', null) ?? resolve(ROOT, 'web/public/catalogue.json')
const cat = loadCatalogue(catPath)
const rankers: RankerName[] = ['drift', 'bandit', 'breed', 'random']

const t0 = Date.now()
const runs: RunResult[] = []
const types = [...new Set(cat.items.map((i) => i.type))]
for (let s = 1; s <= seeds; s++) {
  const people = [...PERSONAS, ...Array.from({ length: randomPer }, (_, k) => randomPersona(s, k, types.length ? types : TYPES))]
  for (const p of people) for (const r of rankers) runs.push(runOne(r, p, cat.items, s, steps))
}
const summary = summarise(runs, cat.items, steps)
const secs = (Date.now() - t0) / 1000

const pct = (x: number) => `${(100 * x).toFixed(1)}%`
console.log(`catalogue: ${cat.items.length} items, ${cat.source}; ${runs.length} runs in ${secs.toFixed(1)} s`)
console.table(
  summary.map((s) => ({
    ranker: s.ranker,
    firstLove: s.firstLoveMedian,
    by25: pct(s.foundBy25),
    love1_50: pct(s.loveEarly),
    love151_200: pct(s.loveLate),
    zLate: s.zLate.toFixed(2),
    topCluster: pct(s.topClusterLast50),
    topType: pct(s.topTypeLast50),
    clusters: s.distinctClustersLast50.toFixed(1),
    div: s.diversityLast50.toFixed(2),
    expl: pct(s.exploreShare),
    sep: s.personaCentroidDistance.toFixed(3),
    xOverlap: pct(s.crossPersonaOverlap),
    profRight: pct(s.profileRight),
    profWrong: pct(s.profileWrong),
  })),
)
for (const s of summary) console.log(s.ranker, Object.entries(s.namedLate).map(([k, v]) => `${k}:${pct(v)}`).join(' '))

if (!quick) {
  const examples = runs.filter((r) => r.seed === 1 && !r.random && r.ranker !== 'random').map((r) => ({ ranker: r.ranker, persona: r.persona, profile: r.profile }))
  const results = { generatedBy: 'sim/run.ts', catalogue: { source: cat.source, synthetic: cat.synthetic, items: cat.items.length }, seeds, randomPersonasPerSeed: randomPer, steps, personas: PERSONAS, summary, examples }
  mkdirSync(resolve(ROOT, 'preview'), { recursive: true })
  writeFileSync(resolve(ROOT, 'sim/results.json'), JSON.stringify(results, null, 1) + '\n')
  writeReport(ROOT, results)
  console.log('wrote sim/results.json, docs/SIMULATION.md, preview/sim_compare.svg')
}
