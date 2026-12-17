/**
 * Direction system: camera moves, light changes, effects, sound and dialogue on one timeline,
 * authored as data (moments.json). Moments can be skipped (jump to their end state) and replayed.
 *
 * A moment is a list of cues. Each cue targets a named channel registered by the app:
 *   { "at": 0, "dur": 1200, "target": "light", "to": { "shift": 1, "warm": 1 }, "ease": "out" }
 *   { "at": 900, "target": "line", "do": "show", "text": "{stopped} people stopped here too." }
 *   { "at": 0, "target": "sound", "do": "play", "name": "swell" }
 *   { "at": 400, "target": "voice", "do": "say", "line": "stop_1", "caption": "…" }
 * Numeric `to` values are tweened from the channel's current values; `do` cues fire once.
 */
export type Ease = 'linear' | 'in' | 'out' | 'inout'

export interface Cue {
  at: number
  dur?: number
  target: string
  to?: Record<string, number>
  do?: string
  ease?: Ease
  [k: string]: unknown
}

export interface Moment {
  id: string
  feel: string // what the person should feel (design intent, shown in the tuning panel)
  skippable?: boolean
  cues: Cue[]
}

export interface Channel {
  get(): Record<string, number>
  set(v: Record<string, number>): void
  act?(cue: Cue, vars: Record<string, string | number>): void
}

const EASE: Record<Ease, (t: number) => number> = {
  linear: (t) => t,
  in: (t) => t * t * t,
  out: (t) => 1 - Math.pow(1 - t, 3),
  inout: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
}

interface Running {
  moment: Moment
  start: number
  fired: Set<number>
  from: Map<number, Record<string, number>>
  vars: Record<string, string | number>
  speed: number
  done: (skipped: boolean) => void
}

export class Director {
  private channels = new Map<string, Channel>()
  private running: Running | null = null
  private raf = 0
  private now: () => number
  private schedule: (cb: () => void) => number
  private cancel: (id: number) => void
  timeScale = 1

  constructor(opts?: { now?: () => number; schedule?: (cb: () => void) => number; cancel?: (id: number) => void }) {
    this.now = opts?.now ?? (() => performance.now())
    this.schedule = opts?.schedule ?? ((cb) => requestAnimationFrame(cb))
    this.cancel = opts?.cancel ?? ((id) => cancelAnimationFrame(id))
  }

  register(name: string, ch: Channel): void {
    this.channels.set(name, ch)
  }

  get playing(): string | null {
    return this.running?.moment.id ?? null
  }

  play(moment: Moment, vars: Record<string, string | number> = {}): Promise<boolean> {
    this.stop(false)
    return new Promise((resolve) => {
      this.running = { moment, start: this.now(), fired: new Set(), from: new Map(), vars, speed: this.timeScale, done: resolve }
      this.tick()
    })
  }

  /** Jump to the end state of the current moment (all cues applied at their final values). */
  skip(): void {
    const r = this.running
    if (!r || r.moment.skippable === false) return
    this.apply(r, Number.POSITIVE_INFINITY)
    this.finish(true)
  }

  stop(complete = false): void {
    if (!this.running) return
    if (complete) this.apply(this.running, Number.POSITIVE_INFINITY)
    this.finish(true)
  }

  duration(m: Moment): number {
    return Math.max(0, ...m.cues.map((c) => c.at + (c.dur ?? 0)))
  }

  private tick = (): void => {
    const r = this.running
    if (!r) return
    const t = (this.now() - r.start) * r.speed
    this.apply(r, t)
    if (t >= this.duration(r.moment)) {
      this.finish(false)
      return
    }
    this.raf = this.schedule(this.tick)
  }

  private apply(r: Running, t: number): void {
    r.moment.cues.forEach((c, i) => {
      if (t < c.at) return
      const ch = this.channels.get(c.target)
      if (!ch) return
      if (c.to) {
        if (!r.from.has(i)) r.from.set(i, { ...ch.get() })
        const from = r.from.get(i)!
        const p = c.dur ? Math.min(1, (t - c.at) / c.dur) : 1
        const e = EASE[c.ease ?? 'out'](p)
        const v: Record<string, number> = {}
        for (const [k, to] of Object.entries(c.to)) v[k] = (from[k] ?? 0) + (to - (from[k] ?? 0)) * e
        ch.set(v)
      } else if (c.do && !r.fired.has(i)) {
        r.fired.add(i)
        ch.act?.(c, r.vars)
      }
    })
  }

  private finish(skipped: boolean): void {
    const r = this.running
    this.cancel(this.raf)
    this.running = null
    r?.done(skipped)
  }
}

export function fill(text: string, vars: Record<string, string | number>): string {
  return text.replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? ''))
}
