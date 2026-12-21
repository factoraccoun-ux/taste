/**
 * Shared types for the taste model. Mirrors `engine/taste_engine/features.py`:
 * every item carries the same ten perceptual axes, each 0..1, so taste learned
 * on mugs carries over to bags.
 */

export const AXES = [
  'weight', //   light, airy 0 .. heavy, solid 1
  'softness', // sharp, hard 0 .. soft, rounded 1
  'warmth', //   cool 0 .. warm 1
  'vivid', //    muted 0 .. vivid 1
  'light', //    dark 0 .. pale 1
  'ornament', // plain 0 .. detailed 1
  'shine', //    matte 0 .. glossy 1
  'era', //      old, classic 0 .. futuristic 1
  'organic', //  machined 0 .. handmade, natural 1
  'precious', // everyday 0 .. precious 1
] as const

export type Axis = (typeof AXES)[number]

export type Features = Record<Axis, number>

export interface Item {
  id: string
  type: string
  studio: string
  name: string
  features: Features
  /** Breeding generation (0 = launch collection). */
  generation?: number
  /** Parent item ids when bred. */
  parents?: string[]
  /** Optional material ids (engine `materials.py`), largest area first. Used for "You stop for brass." */
  materials?: string[]
}

/** One implicit observation of one item. There is no like button. */
export interface Signal {
  itemId: string
  /** Time the item was on screen and settled, in ms. */
  dwellMs: number
  /** Scrolled back to it after leaving. */
  returned?: boolean
  /** Opened it / pinched in / looked closer. */
  zoomed?: boolean
  /** Flicked past it fast, deliberately. */
  skipped?: boolean
  /** Timestamp (ms). */
  t: number
}

/**
 * What a model believes about a person, in a shape the profile writer can read.
 * `lean` is signed -1..1 (towards the low or the high pole of the axis);
 * `confidence` is 0..1; affinities are signed -1..1.
 */
export interface AxisPrefs {
  lean: Record<Axis, number>
  confidence: Record<Axis, number>
  /** Engagement-weighted centre of what held attention (0..1 per axis). */
  level: Record<Axis, number>
  types: Record<string, number>
  studios: Record<string, number>
  materials: Record<string, number>
  /** Number of observations so far. */
  signals: number
  /** Axes the person said were wrong, with the sign that was rejected. */
  corrected: Partial<Record<Axis, number>>
  /** Muted type/studio/material keys (said to be wrong). */
  muted: string[]
}

/** A correction: "that's not me" on one sentence of the profile. */
export type Correction =
  | { kind: 'axis'; axis: Axis; sign: number }
  | { kind: 'type' | 'studio' | 'material'; key: string; sign: number }

export type Reason = 'taste' | 'explore'

export interface Pick {
  item: Item
  reason: Reason
}

export type Rng = () => number

export interface Ranker {
  readonly name: string
  observe(item: Item, signal: Signal): void
  next(pool: readonly Item[], seen: ReadonlySet<string>, rng: Rng): Pick
  snapshot(): AxisPrefs
  /** Apply a "that's not me" correction from the profile. */
  correct(c: Correction): void
}
