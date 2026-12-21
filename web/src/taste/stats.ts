import { AXES, type Axis, type AxisPrefs, type Correction, type Item } from './types'

/** Every ranker keeps one of these, so profiles are written the same way whichever ranker serves. */

const axisRecord = (v: number | ((a: Axis) => number)): Record<Axis, number> =>
  Object.fromEntries(AXES.map((a) => [a, typeof v === 'function' ? v(a) : v])) as Record<Axis, number>

interface KeyStat {
  w: number // decayed count
  s: number // decayed sum of (y - running mean)
  at: number // step of last update (for lazy decay)
}

export const STATS = {
  /** Per-observation decay: half-life of about 46 items. Taste can move. */
  DECAY: 0.985,
  /** Pseudo-count that shrinks type/studio/material affinities towards zero. */
  KEY_PRIOR: 3,
  /** Affinity gain before tanh. */
  KEY_GAIN: 2.5,
  /** Signals at which axis confidence reaches one half. */
  CONF_HALF: 15,
  /** A correction pushes the lean this far the other way; fades as new evidence arrives. */
  CORRECTION_PUSH: 0.2,
  CORRECTION_FADE: 25,
  /** Ridge prior on the preference vector. */
  RIDGE: 1.5,
  /** lean = tanh(LEAN_GAIN * slope). */
  LEAN_GAIN: 1,
} as const

const D1 = AXES.length + 1

/** Solve A x = b for a small system (Gaussian elimination with partial pivoting). */
export function solve(A: number[][], b: number[]): number[] {
  const n = b.length
  const M = A.map((row, i) => [...row, b[i]])
  for (let c = 0; c < n; c++) {
    let p = c
    for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r
    ;[M[c], M[p]] = [M[p], M[c]]
    const d = M[c][c] || 1e-9
    for (let r = c + 1; r < n; r++) {
      const f = M[r][c] / d
      if (f) for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k]
    }
  }
  const x = new Array(n).fill(0)
  for (let r = n - 1; r >= 0; r--) {
    let s = M[r][n]
    for (let k = r + 1; k < n; k++) s -= M[r][k] * x[k]
    x[r] = s / (M[r][r] || 1e-9)
  }
  return x
}

export class TasteStats {
  n = 0
  private W = 0
  private Sy = 0
  private Sx = axisRecord(0)
  /** Ridge regression sums over [1, f - 0.5]. */
  private A: number[][] = Array.from({ length: D1 }, () => new Array(D1).fill(0))
  private b: number[] = new Array(D1).fill(0)
  private theta: number[] | null = null
  private posW = 0
  private posX = axisRecord(0)
  private keys = new Map<string, KeyStat>()
  private corrected: Partial<Record<Axis, number>> = {}
  private correctedAt: Partial<Record<Axis, number>> = {}
  private muted = new Set<string>()

  constructor(private readonly decay: number = STATS.DECAY) {}

  get meanY(): number {
    return this.W > 0 ? this.Sy / this.W : 0
  }

  observe(item: Item, y: number): void {
    const d = this.decay
    const ybar = this.meanY
    this.n++
    this.W = this.W * d + 1
    this.Sy = this.Sy * d + y
    const pw = Math.max(0, y)
    this.posW = this.posW * d + pw
    for (const a of AXES) {
      const x = item.features[a]
      this.Sx[a] = this.Sx[a] * d + x
      this.posX[a] = this.posX[a] * d + pw * x
    }
    const x = [1, ...AXES.map((a) => item.features[a] - 0.5)]
    for (let i = 0; i < D1; i++) {
      this.b[i] = this.b[i] * d + x[i] * y
      const Ai = this.A[i]
      for (let j = 0; j < D1; j++) Ai[j] = Ai[j] * d + x[i] * x[j]
    }
    this.theta = null
    const yc = y - ybar
    this.bump(`type:${item.type}`, yc)
    this.bump(`studio:${item.studio}`, yc)
    const mats = uniqueMaterialWords(item.materials ?? [])
    for (const m of mats) this.bump(`material:${m}`, yc)
  }

  private bump(key: string, yc: number): void {
    const k = this.keys.get(key) ?? { w: 0, s: 0, at: this.n }
    const f = Math.pow(this.decay, this.n - k.at)
    k.w = k.w * f + 1
    k.s = k.s * f + yc
    k.at = this.n
    this.keys.set(key, k)
  }

  /** Mean of everything shown (what the person was offered). */
  baseline(a: Axis): number {
    return this.W > 0 ? this.Sx[a] / this.W : 0.5
  }

  /** Engagement-weighted centre of what held attention. */
  liked(a: Axis): number {
    return this.posW > 1e-6 ? this.posX[a] / this.posW : this.baseline(a)
  }

  /**
   * The preference vector: a decayed ridge regression of engagement on the ten axes
   * (all at once, so correlated axes do not take credit for each other). Unlike a plain
   * correlation, a regression slope is not flattened when the feed narrows onto what you
   * like. Cached until the next signal.
   */
  preference(): number[] {
    if (this.theta) return this.theta
    const A = this.A.map((r, i) => r.map((v, j) => v + (i === j && i > 0 ? STATS.RIDGE : 0)))
    this.theta = solve(A, this.b)
    return this.theta
  }

  /** Signed lean -1..1 from the preference vector, plus any fading correction. */
  lean(a: Axis): number {
    let r = this.n >= 2 ? Math.tanh(STATS.LEAN_GAIN * this.preference()[AXES.indexOf(a) + 1]) : 0
    const c = this.corrected[a]
    if (c !== undefined) {
      const since = this.n - (this.correctedAt[a] ?? this.n)
      r += -STATS.CORRECTION_PUSH * c * (STATS.CORRECTION_FADE / (STATS.CORRECTION_FADE + since))
    }
    return Math.max(-1, Math.min(1, r))
  }

  /** Axes the person corrected, with the rejected sign. */
  get correctedAxes(): Readonly<Partial<Record<Axis, number>>> {
    return this.corrected
  }

  confidence(): number {
    return this.n / (this.n + STATS.CONF_HALF)
  }

  affinity(key: string): number {
    if (this.muted.has(key)) return 0
    const k = this.keys.get(key)
    if (!k) return 0
    const f = Math.pow(this.decay, this.n - k.at)
    return Math.tanh((STATS.KEY_GAIN * (k.s * f)) / (k.w * f + STATS.KEY_PRIOR))
  }

  snapshot(): AxisPrefs {
    const types: Record<string, number> = {}
    const studios: Record<string, number> = {}
    const materials: Record<string, number> = {}
    for (const key of this.keys.keys()) {
      const [kind, name] = splitKey(key)
      const v = this.affinity(key)
      if (kind === 'type') types[name] = v
      else if (kind === 'studio') studios[name] = v
      else if (kind === 'material') materials[name] = v
    }
    const conf = this.confidence()
    return {
      lean: axisRecord((a) => this.lean(a)),
      confidence: axisRecord(() => conf),
      level: axisRecord((a) => this.liked(a)),
      types,
      studios,
      materials,
      signals: this.n,
      corrected: { ...this.corrected },
      muted: [...this.muted],
    }
  }

  /**
   * "That's not me." For an axis: forget what was learned about it (covariance reset),
   * move the liked centre slightly to the other side, and push the lean the other way
   * for a while. For a type/studio/material: mute it.
   */
  correct(c: Correction): void {
    if (c.kind === 'axis') {
      const a = c.axis
      // forget what the preference vector learned about this axis
      const i = AXES.indexOf(a) + 1
      this.b[i] = 0
      for (let j = 0; j < D1; j++) if (j !== i) this.A[i][j] = this.A[j][i] = 0
      this.theta = null
      if (this.W > 0) {
        const mx = this.Sx[a] / this.W
        const target = Math.max(0, Math.min(1, mx - 0.1 * Math.sign(c.sign)))
        this.posX[a] = target * this.posW
      }
      this.corrected[a] = Math.sign(c.sign) || 1
      this.correctedAt[a] = this.n
    } else {
      const key = `${c.kind}:${c.key}`
      this.muted.add(key)
      this.keys.delete(key)
    }
  }
}

function splitKey(key: string): [string, string] {
  const i = key.indexOf(':')
  return [key.slice(0, i), key.slice(i + 1)]
}

/** Material id (engine) -> the word a person would use. */
export const MATERIAL_WORDS: Record<string, string> = {
  brass_polished: 'brass',
  brass_aged: 'brass',
  gold_18k: 'gold',
  rose_gold: 'rose gold',
  silver: 'silver',
  steel_brushed: 'steel',
  steel_polished: 'steel',
  blackened_steel: 'blackened steel',
  gunmetal: 'gunmetal',
  bronze: 'bronze',
  copper: 'copper',
  aluminium_anodised: 'aluminium',
  glaze_gloss: 'glazed stoneware',
  glaze_satin: 'glazed stoneware',
  glaze_speckle: 'speckled glaze',
  porcelain_matte: 'porcelain',
  raw_clay: 'raw clay',
  oak: 'oak',
  walnut: 'walnut',
  ash: 'pale ash',
  ebonised: 'blackened wood',
  cherry: 'cherry wood',
  acetate: 'acetate',
  tortoise: 'tortoiseshell',
  acetate_clear: 'clear acetate',
  nylon_matte: 'nylon',
  nylon_tech: 'nylon',
  rubber: 'rubber',
  lacquer: 'lacquer',
  enamel: 'enamel',
  calf_smooth: 'leather',
  leather_pebbled: 'leather',
  patent: 'patent leather',
  suede: 'suede',
  boucle: 'bouclé',
  wool_felt: 'felt',
  linen: 'linen',
  canvas: 'canvas',
  corduroy: 'corduroy',
  mesh: 'mesh',
  concrete: 'concrete',
  marble: 'marble',
  onyx: 'onyx',
  travertine: 'travertine',
  pearl: 'pearl',
  glass_smoked: 'smoked glass',
  glass_opal: 'opal glass',
  paper: 'paper',
}

export function materialWord(id: string): string {
  return MATERIAL_WORDS[id] ?? id.replace(/_/g, ' ')
}

export function uniqueMaterialWords(ids: readonly string[]): string[] {
  return [...new Set(ids.map(materialWord))]
}
