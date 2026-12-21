/**
 * Catalogue for the simulation. Uses the real collection (web/public/catalogue.json, an array
 * of Item or { items: Item[] }) when it exists; otherwise a synthetic stand-in whose feature
 * distributions follow the studio traits in engine/taste_engine/studios.py and plausible
 * per-type offsets, with correlated noise.
 */
import { existsSync, readFileSync } from 'node:fs'
import { AXES, type Axis, type Features, type Item } from '../web/src/taste/types'
import { gauss, makeRng, pick } from '../web/src/taste/rng'
import { STUDIO_NAMES } from '../web/src/taste/profile'

export const TYPES = ['mug', 'lamp', 'chair', 'sunglasses', 'ring', 'watch', 'handbag', 'cap', 'sneaker']

/** studios.py traits (softness, weight, ornament, era, organic, vivid) + estimates for the
 *  other four axes read off each studio's palette and materials. */
const STUDIO_TRAITS: Record<string, Partial<Features>> = {
  halde: { softness: 0.85, weight: 0.75, ornament: 0.15, era: 0.35, organic: 0.6, vivid: 0.1, warmth: 0.6, light: 0.75, shine: 0.3, precious: 0.2 },
  ferro_nero: { softness: 0.2, weight: 0.6, ornament: 0.45, era: 0.3, organic: 0.15, vivid: 0.3, warmth: 0.55, light: 0.15, shine: 0.85, precious: 0.6 },
  kiln_moss: { softness: 0.65, weight: 0.7, ornament: 0.35, era: 0.15, organic: 0.95, vivid: 0.15, warmth: 0.75, light: 0.45, shine: 0.45, precious: 0.1 },
  ondine: { softness: 0.8, weight: 0.3, ornament: 0.4, era: 0.45, organic: 0.8, vivid: 0.15, warmth: 0.3, light: 0.7, shine: 0.7, precious: 0.55 },
  brut_office: { softness: 0.1, weight: 0.95, ornament: 0.05, era: 0.55, organic: 0.05, vivid: 0.2, warmth: 0.4, light: 0.5, shine: 0.3, precious: 0.1 },
  sunday_pop: { softness: 0.9, weight: 0.6, ornament: 0.2, era: 0.25, organic: 0.3, vivid: 0.85, warmth: 0.7, light: 0.75, shine: 0.7, precious: 0.15 },
  nocturne: { softness: 0.45, weight: 0.7, ornament: 0.2, era: 0.7, organic: 0.2, vivid: 0.05, warmth: 0.35, light: 0.1, shine: 0.5, precious: 0.5 },
  paper_moon: { softness: 0.4, weight: 0.15, ornament: 0.1, era: 0.4, organic: 0.55, vivid: 0.05, warmth: 0.5, light: 0.85, shine: 0.15, precious: 0.1 },
  oxblood_co: { softness: 0.5, weight: 0.7, ornament: 0.55, era: 0.1, organic: 0.6, vivid: 0.15, warmth: 0.8, light: 0.35, shine: 0.45, precious: 0.4 },
  lido: { softness: 0.6, weight: 0.45, ornament: 0.45, era: 0.2, organic: 0.4, vivid: 0.5, warmth: 0.7, light: 0.6, shine: 0.7, precious: 0.45 },
  signal_works: { softness: 0.25, weight: 0.5, ornament: 0.5, era: 0.85, organic: 0.05, vivid: 0.4, warmth: 0.35, light: 0.4, shine: 0.35, precious: 0.15 },
  verdigris: { softness: 0.55, weight: 0.75, ornament: 0.6, era: 0.05, organic: 0.9, vivid: 0.15, warmth: 0.6, light: 0.3, shine: 0.4, precious: 0.35 },
}

/** studios.py metals and materials. */
const STUDIO_MATERIALS: Record<string, { metals: string[]; materials: string[] }> = {
  halde: { metals: ['steel_brushed', 'brass_aged'], materials: ['glaze_satin', 'ash', 'oak', 'boucle', 'wool_felt', 'porcelain_matte'] },
  ferro_nero: { metals: ['brass_polished', 'gold_18k'], materials: ['lacquer', 'walnut', 'calf_smooth', 'glass_smoked', 'onyx', 'marble'] },
  kiln_moss: { metals: ['bronze', 'copper'], materials: ['glaze_speckle', 'glaze_gloss', 'raw_clay', 'oak', 'linen'] },
  ondine: { metals: ['silver', 'steel_polished'], materials: ['pearl', 'glass_opal', 'porcelain_matte', 'acetate_clear', 'glaze_gloss'] },
  brut_office: { metals: ['steel_brushed', 'blackened_steel', 'aluminium_anodised'], materials: ['concrete', 'nylon_matte', 'canvas', 'oak', 'rubber'] },
  sunday_pop: { metals: ['steel_polished', 'brass_polished'], materials: ['enamel', 'lacquer', 'glaze_gloss', 'corduroy', 'canvas', 'acetate'] },
  nocturne: { metals: ['gunmetal', 'blackened_steel', 'steel_polished'], materials: ['calf_smooth', 'suede', 'glass_smoked', 'onyx', 'ebonised', 'patent'] },
  paper_moon: { metals: ['steel_brushed', 'brass_aged'], materials: ['ash', 'paper', 'porcelain_matte', 'linen', 'glass_opal'] },
  oxblood_co: { metals: ['brass_aged', 'brass_polished', 'bronze'], materials: ['calf_smooth', 'leather_pebbled', 'suede', 'walnut', 'cherry', 'canvas'] },
  lido: { metals: ['gold_18k', 'brass_polished'], materials: ['tortoise', 'acetate', 'enamel', 'linen', 'glaze_gloss', 'canvas'] },
  signal_works: { metals: ['aluminium_anodised', 'steel_brushed', 'gunmetal'], materials: ['nylon_matte', 'nylon_tech', 'rubber', 'mesh', 'canvas'] },
  verdigris: { metals: ['bronze', 'copper', 'brass_aged'], materials: ['travertine', 'walnut', 'suede', 'glaze_speckle', 'raw_clay'] },
}

const TYPE_OFFSETS: Record<string, Partial<Features>> = {
  mug: { weight: 0.05, precious: -0.15, shine: 0.05, organic: 0.1 },
  lamp: { light: 0.05, ornament: 0.05 },
  chair: { weight: 0.15, precious: -0.05 },
  sunglasses: { shine: 0.15, weight: -0.2, era: 0.05 },
  ring: { weight: -0.25, precious: 0.3, shine: 0.2 },
  watch: { precious: 0.2, shine: 0.1, ornament: 0.1, era: 0.05 },
  handbag: { softness: 0.1, organic: 0.05, precious: 0.05 },
  cap: { weight: -0.2, softness: 0.15, precious: -0.2, shine: -0.2 },
  sneaker: { softness: 0.1, era: 0.15, precious: -0.15 },
}

const METAL_FIRST = new Set(['ring', 'watch'])
const clamp01 = (x: number): number => Math.min(1, Math.max(0, x))

export function syntheticCatalogue(perCell = 14, seed = 7): Item[] {
  const rng = makeRng(seed)
  const items: Item[] = []
  for (const type of TYPES) {
    for (const studio of Object.keys(STUDIO_TRAITS)) {
      for (let k = 0; k < perCell; k++) {
        const z1 = gauss(rng) // rough, handmade vs smooth, made
        const z2 = gauss(rng) // dark luxe vs pale plain
        const f = {} as Features
        for (const a of AXES) {
          const base = (STUDIO_TRAITS[studio][a] ?? 0.5) + (TYPE_OFFSETS[type][a] ?? 0)
          f[a] = base + 0.12 * gauss(rng)
        }
        f.organic += 0.06 * z1
        f.era -= 0.05 * z1
        f.shine -= 0.04 * z1
        f.light -= 0.06 * z2
        f.precious += 0.05 * z2
        f.shine += 0.04 * z2
        for (const a of AXES) f[a] = Math.round(clamp01(f[a]) * 1e4) / 1e4
        const m = STUDIO_MATERIALS[studio]
        const materials = METAL_FIRST.has(type)
          ? [pick(rng, m.metals), pick(rng, m.materials)]
          : rng() < 0.55
            ? [pick(rng, m.materials), pick(rng, m.metals)]
            : [pick(rng, m.materials)]
        const id = `${type}-${studio}-${String(k).padStart(3, '0')}`
        items.push({ id, type, studio, name: `${STUDIO_NAMES[studio]} ${type} ${k + 1}`, features: f, generation: 0, parents: [], materials })
      }
    }
  }
  return items
}

export interface LoadedCatalogue {
  items: Item[]
  source: string
  synthetic: boolean
}

function valid(i: unknown): i is Item {
  const x = i as Item
  return !!x && typeof x.id === 'string' && typeof x.type === 'string' && typeof x.studio === 'string' && !!x.features && AXES.every((a: Axis) => typeof x.features[a] === 'number')
}

export function loadCatalogue(path: string | null): LoadedCatalogue {
  if (path && existsSync(path)) {
    const raw = JSON.parse(readFileSync(path, 'utf8'))
    const arr: unknown[] = Array.isArray(raw) ? raw : Array.isArray(raw?.items) ? raw.items : []
    const items = arr.filter(valid).map((i) => ({ ...i, materials: i.materials ?? [] }))
    if (items.length >= 200) return { items, source: path, synthetic: false }
    console.warn(`catalogue at ${path} has ${items.length} valid items (need 200); using synthetic`)
  }
  return { items: syntheticCatalogue(), source: 'synthetic (sim/catalogue.ts)', synthetic: true }
}
