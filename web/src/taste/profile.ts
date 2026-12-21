import { AXES, type Axis, type AxisPrefs, type Correction } from './types'
import { STATS } from './stats'

/**
 * The taste profile in plain words, the kind of thing a person would screenshot.
 *
 * Rules: talk only about things (shapes, colours, materials, kinds of object), never about
 * the person's life, mood, body, money or identity. Pairs and contrasts first ("heavy things
 * that look soft"), single axes after. Say "still learning" until there is enough to go on.
 * Every sentence carries the corrections that undo it, so "that's not me" works on it.
 */

export const PROFILE = {
  /** Signals needed before anything is said with confidence. */
  MIN_SIGNALS: 12,
  /** |lean| x confidence needed to state an axis. */
  STRONG: 0.2,
  /** ... or to mention it as an early guess. */
  TENTATIVE: 0.1,
  /** Affinity needed to name a type, studio or material. */
  AFFINITY: 0.3,
  /** After a correction, the same claim needs this much new evidence. */
  RECLAIM: 0.5,
  MAX_SENTENCES: 5,
} as const

export interface ProfileSentence {
  id: string
  text: string
  /** An early guess, to be shown quieter. */
  tentative: boolean
  /** What "that's not me" on this sentence does. Empty for notes that claim nothing. */
  corrections: Correction[]
}

export interface Profile {
  learning: boolean
  sentences: ProfileSentence[]
}

type Pole = '+' | '-'

/** One-axis sentences. */
const SINGLE: Record<Axis, Record<Pole, string>> = {
  weight: { '+': 'You like things with real weight.', '-': 'Light, airy things hold you.' },
  softness: { '+': 'Soft, rounded edges hold you.', '-': 'You like a sharp edge.' },
  warmth: { '+': 'Warm colours, mostly.', '-': 'Cool colours, mostly.' },
  vivid: { '+': 'You like one loud colour.', '-': 'Quiet colours. Nothing shouts.' },
  light: { '+': 'Pale things, mostly.', '-': 'You like dark things.' },
  ornament: { '+': 'You like detail you only find on the second look.', '-': 'Plain, with nothing added.' },
  shine: { '+': 'You like a surface that catches the light.', '-': 'Matte over glossy.' },
  era: { '+': 'Things that look a decade early.', '-': 'Things that look like they have been around for years.' },
  organic: { '+': 'You like the mark of a hand.', '-': 'You like things that look machined.' },
  precious: { '+': 'You stop for precious things.', '-': 'Everyday things, not treasures.' },
}

/** Word for each pole, used in "Noted: not so heavy." */
const ADJ: Record<Axis, Record<Pole, string>> = {
  weight: { '+': 'heavy', '-': 'light' },
  softness: { '+': 'soft', '-': 'sharp' },
  warmth: { '+': 'warm', '-': 'cool' },
  vivid: { '+': 'loud', '-': 'quiet' },
  light: { '+': 'pale', '-': 'dark' },
  ornament: { '+': 'detailed', '-': 'plain' },
  shine: { '+': 'glossy', '-': 'matte' },
  era: { '+': 'futuristic', '-': 'classic' },
  organic: { '+': 'handmade', '-': 'machined' },
  precious: { '+': 'precious', '-': 'everyday' },
}

/** Pair sentences, keyed "axisA+|axisB-" with A before B in AXES order. */
const PAIRS: Record<string, string> = {
  'weight+|softness+': 'You like heavy things that look soft.',
  'weight+|softness-': 'You like weight and hard edges.',
  'weight-|softness+': 'Light things with soft edges.',
  'weight-|softness-': 'Fine, sharp and light, like a pen line.',
  'warmth+|vivid+': 'Warm colours, turned up.',
  'warmth+|vivid-': 'Warm colours, never loud.',
  'warmth-|vivid+': 'Cool colours, turned up loud.',
  'warmth-|vivid-': 'Cool, quiet colours.',
  'light+|shine+': 'Pale and glossy, like porcelain.',
  'light+|shine-': 'Pale and chalky. No shine.',
  'light-|shine+': 'Dark things that catch the light.',
  'light-|shine-': 'Dark and matte. Nothing reflects.',
  'era+|organic+': 'New forms that still look grown.',
  'era+|organic-': 'Machined and new. Instruments, not ornaments.',
  'era-|organic+': 'Old things with the mark of a hand.',
  'era-|organic-': 'Classic and exact: old ideas, made precisely.',
  'ornament+|precious+': 'Fine detail on precious things.',
  'ornament+|precious-': 'Lots of detail on everyday things.',
  'ornament-|precious+': 'Precious, but never fussy.',
  'ornament-|precious-': 'Plain, everyday, honest things.',
  'weight+|precious+': 'Precious things with real heft.',
  'weight-|precious+': 'Small, light treasures.',
  'softness+|shine+': 'Soft shapes with a gloss on them.',
  'softness-|shine-': 'Hard edges, matte finish.',
  'warmth+|light+': 'Warm and pale: cream, oat, bone.',
  'warmth+|light-': 'Warm and dark: walnut, oxblood, tobacco.',
  'warmth-|light+': 'Cool and pale, like fog.',
  'warmth-|light-': 'Cool and dark, like deep water.',
  'softness+|organic+': 'Soft, grown shapes. Nothing machined.',
  'softness-|organic-': 'Hard, machined, precise.',
  'weight+|light-': 'Heavy and dark.',
  'weight-|light+': 'Light and pale, almost nothing there.',
  'vivid+|light+': 'One bright colour on a lot of cream.',
  'vivid-|light-': 'Dark and hushed.',
}

const TYPE_PLURAL: Record<string, string> = {
  mug: 'mugs',
  lamp: 'lamps',
  chair: 'chairs',
  sunglasses: 'sunglasses',
  ring: 'rings',
  watch: 'watches',
  handbag: 'bags',
  cap: 'caps',
  sneaker: 'sneakers',
}

/** Display names of the twelve fictional studios (engine `studios.py`). */
export const STUDIO_NAMES: Record<string, string> = {
  halde: 'Halde',
  ferro_nero: 'Ferro Nero',
  kiln_moss: 'Kiln & Moss',
  ondine: 'Ondine',
  brut_office: 'Brut Office',
  sunday_pop: 'Sunday Pop',
  nocturne: 'Nocturne',
  paper_moon: 'Paper Moon',
  oxblood_co: 'Oxblood & Co.',
  lido: 'Lido',
  signal_works: 'Signal Works',
  verdigris: 'Verdigris',
}

export const LEARNING_LINE = 'Still learning. This fills in as you look around.'
export const EARLY_LINE = 'Early guesses, so far:'

const pole = (v: number): Pole => (v >= 0 ? '+' : '-')
const sgn = (p: Pole): number => (p === '+' ? 1 : -1)
const cap = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1)
const plural = (t: string): string => TYPE_PLURAL[t] ?? `${t}s`
const studioName = (s: string): string => STUDIO_NAMES[s] ?? cap(s.replace(/_/g, ' '))

function joinAnd(words: string[]): string {
  if (words.length <= 1) return words.join('')
  return `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

/** Every sentence this module can produce (for tone tests). */
export function allTemplates(): string[] {
  const out = [LEARNING_LINE, EARLY_LINE, ...Object.values(PAIRS)]
  for (const a of AXES) out.push(SINGLE[a]['+'], SINGLE[a]['-'], `Noted: not so ${ADJ[a]['+']}.`, `Noted: not so ${ADJ[a]['-']}.`)
  return out
}

interface AxisClaim {
  axis: Axis
  pole: Pole
  strength: number
}

function axisClaims(p: AxisPrefs): { claims: AxisClaim[]; noted: AxisClaim[] } {
  const claims: AxisClaim[] = []
  const noted: AxisClaim[] = []
  for (const a of AXES) {
    const lean = p.lean[a] ?? 0
    const strength = Math.abs(lean) * (p.confidence[a] ?? 0)
    const rejected = p.corrected[a]
    if (rejected !== undefined) {
      // The person said this was wrong. Only claim it again on strong new evidence,
      // and say that the correction was heard.
      if (Math.sign(lean) === rejected && Math.abs(lean) < PROFILE.RECLAIM) {
        noted.push({ axis: a, pole: rejected > 0 ? '+' : '-', strength: 1 })
        continue
      }
      if (Math.sign(lean) !== rejected) {
        noted.push({ axis: a, pole: rejected > 0 ? '+' : '-', strength: 1 })
        if (strength < PROFILE.STRONG) continue
      }
    }
    if (strength >= PROFILE.TENTATIVE) claims.push({ axis: a, pole: pole(lean), strength })
  }
  claims.sort((x, y) => y.strength - x.strength)
  return { claims, noted }
}

function pairKey(a: AxisClaim, b: AxisClaim): string {
  const [x, y] = AXES.indexOf(a.axis) < AXES.indexOf(b.axis) ? [a, b] : [b, a]
  return `${x.axis}${x.pole}|${y.axis}${y.pole}`
}

const axisCorrection = (c: AxisClaim): Correction => ({ kind: 'axis', axis: c.axis, sign: sgn(c.pole) })

/** Write the profile. Pure. */
export function describe(p: AxisPrefs, opts: { max?: number } = {}): Profile {
  const max = opts.max ?? PROFILE.MAX_SENTENCES
  const learning = p.signals < PROFILE.MIN_SIGNALS
  const { claims, noted } = axisClaims(p)
  const out: ProfileSentence[] = []

  // 1. axes, pairs first
  const used = new Set<Axis>()
  const axisSentences: ProfileSentence[] = []
  for (const c of claims) {
    if (used.has(c.axis)) continue
    let partner: AxisClaim | null = null
    for (const d of claims) {
      if (d === c || used.has(d.axis)) continue
      if (PAIRS[pairKey(c, d)] && (!partner || d.strength > partner.strength)) partner = d
    }
    const tentative = learning || (partner ? Math.min(c.strength, partner.strength) : c.strength) < PROFILE.STRONG
    if (partner) {
      used.add(c.axis).add(partner.axis)
      const key = pairKey(c, partner)
      axisSentences.push({ id: `axes:${key}`, text: PAIRS[key], tentative, corrections: [axisCorrection(c), axisCorrection(partner)] })
    } else {
      used.add(c.axis)
      axisSentences.push({ id: `axis:${c.axis}${c.pole}`, text: SINGLE[c.axis][c.pole], tentative, corrections: [axisCorrection(c)] })
    }
  }

  // 2. kinds of things, studios, materials (only once there is enough to go on)
  const keySentences: ProfileSentence[] = []
  if (!learning) {
    const muted = new Set(p.muted)
    const ranked = (rec: Record<string, number>, kind: string) =>
      Object.entries(rec)
        .filter(([k]) => !muted.has(`${kind}:${k}`))
        .sort((x, y) => y[1] - x[1])
    const types = ranked(p.types, 'type')
    const liked = types.filter(([, v]) => v >= PROFILE.AFFINITY).slice(0, 2)
    if (liked.length) {
      const words = liked.map(([t]) => plural(t))
      keySentences.push({
        id: `type:${liked.map(([t]) => t).join('+')}`,
        text: `${cap(joinAnd(words))} hold you longest.`,
        tentative: false,
        corrections: liked.map(([t]) => ({ kind: 'type', key: t, sign: 1 }) as Correction),
      })
    } else {
      const disliked = types.filter(([, v]) => v <= -PROFILE.AFFINITY).slice(-1)
      if (disliked.length) {
        const [t] = disliked[0]
        keySentences.push({ id: `type:${t}-`, text: `${cap(plural(t))}, not so much.`, tentative: false, corrections: [{ kind: 'type', key: t, sign: -1 }] })
      }
    }
    const mats = ranked(p.materials, 'material').filter(([, v]) => v >= PROFILE.AFFINITY).slice(0, 2)
    if (mats.length) {
      keySentences.push({
        id: `material:${mats.map(([m]) => m).join('+')}`,
        text: `You stop for ${joinAnd(mats.map(([m]) => m))}.`,
        tentative: false,
        corrections: mats.map(([m]) => ({ kind: 'material', key: m, sign: 1 }) as Correction),
      })
    }
    const st = ranked(p.studios, 'studio').filter(([, v]) => v >= PROFILE.AFFINITY)
    if (st.length) {
      const [s] = st[0]
      keySentences.push({ id: `studio:${s}`, text: `You keep stopping at ${studioName(s)}.`, tentative: false, corrections: [{ kind: 'studio', key: s, sign: 1 }] })
    }
  }

  // 3. assemble: confident axis lines, then things, then early guesses to reach three
  const confident = axisSentences.filter((s) => !s.tentative)
  const early = axisSentences.filter((s) => s.tentative)
  if (learning) out.push({ id: 'learning', text: LEARNING_LINE, tentative: false, corrections: [] })
  if (noted.length) {
    const n = noted[0]
    out.push({ id: `noted:${n.axis}`, text: `Noted: not so ${ADJ[n.axis][n.pole]}.`, tentative: false, corrections: [] })
  }
  out.push(...confident.slice(0, 3), ...keySentences)
  const room = learning ? 1 : Math.max(0, 3 - out.length)
  if (room > 0 && early.length) {
    if (!learning) out.push({ id: 'early', text: EARLY_LINE, tentative: true, corrections: [] })
    out.push(...early.slice(0, room))
  }
  if (out.length === 0) out.push({ id: 'learning', text: LEARNING_LINE, tentative: false, corrections: [] })
  return { learning, sentences: out.slice(0, max) }
}

/**
 * Apply "that's not me" to a snapshot, so the profile changes at once (the ranker gets the
 * same correction through `ranker.correct`). Pure: returns a new snapshot.
 * Axis: evidence is dropped and the lean is pushed a little the other way (STATS.CORRECTION_PUSH).
 * Type/studio/material: muted.
 */
export function applyCorrections(p: AxisPrefs, cs: readonly Correction[]): AxisPrefs {
  const q: AxisPrefs = {
    ...p,
    lean: { ...p.lean },
    level: { ...p.level },
    confidence: { ...p.confidence },
    types: { ...p.types },
    studios: { ...p.studios },
    materials: { ...p.materials },
    corrected: { ...p.corrected },
    muted: [...p.muted],
  }
  for (const c of cs) {
    if (c.kind === 'axis') {
      const s = Math.sign(c.sign) || 1
      q.lean[c.axis] = -STATS.CORRECTION_PUSH * s
      q.corrected[c.axis] = s
    } else {
      const rec = c.kind === 'type' ? q.types : c.kind === 'studio' ? q.studios : q.materials
      delete rec[c.key]
      const key = `${c.kind}:${c.key}`
      if (!q.muted.includes(key)) q.muted.push(key)
    }
  }
  return q
}

/** Plain-text version for a share card. */
export function profileText(p: AxisPrefs): string {
  return describe(p)
    .sentences.map((s) => s.text)
    .join(' ')
}
