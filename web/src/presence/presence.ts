/**
 * Character system. Taste has no human character (see docs/DECISIONS.md): its character is the
 * gallery itself — the light that watches over the object. It has states (idle, listen, think,
 * talk, react) blended smoothly, and the usual character behaviours mapped onto light:
 *
 *   breathing  -> a slow swell in light level
 *   blinking   -> a brief, rare dip, like a filament flicker
 *   looking at -> the light leans toward what you touch or focus
 *   mouth      -> light level follows the voice bus amplitude while talking
 *
 * A future drawn or modelled guide character can bind to the same output (see the
 * `character_guide` slot in public/assets/manifest.json) without code changes elsewhere.
 */
export type PresenceState = 'idle' | 'listen' | 'think' | 'talk' | 'react'

export interface PresencePose {
  level: number // light level offset, -1..1
  warmth: number // 0..1
  breatheAmp: number
  breatheHz: number
  lookX: number // -1..1
  lookY: number
  attention: number // 0..1, how focused the light is
}

export const POSES: Record<PresenceState, PresencePose> = {
  idle: { level: 0, warmth: 0.2, breatheAmp: 0.05, breatheHz: 0.12, lookX: 0, lookY: 0, attention: 0.3 },
  listen: { level: 0.25, warmth: 0.6, breatheAmp: 0.03, breatheHz: 0.1, lookX: 0, lookY: -0.1, attention: 0.85 },
  think: { level: -0.15, warmth: 0.35, breatheAmp: 0.08, breatheHz: 0.22, lookX: -0.3, lookY: -0.3, attention: 0.5 },
  talk: { level: 0.15, warmth: 0.5, breatheAmp: 0.02, breatheHz: 0.1, lookX: 0, lookY: 0, attention: 0.7 },
  react: { level: 0.5, warmth: 0.9, breatheAmp: 0.0, breatheHz: 0.1, lookX: 0, lookY: 0, attention: 1 },
}

export interface PresenceOutput extends PresencePose {
  blink: number // 0..1 (1 = mid-blink)
  mouth: number // 0..1
  state: PresenceState
}

export class Presence {
  state: PresenceState = 'idle'
  private cur: PresencePose = { ...POSES.idle }
  private t = 0
  private nextBlink = 3
  private blinkT = -1
  private look = { x: 0, y: 0, until: 0 }
  voiceLevel: () => number = () => 0
  blend = 2.2 // per second; higher = snappier state changes
  private rng: () => number

  constructor(rng: () => number = Math.random) {
    this.rng = rng
    this.nextBlink = 3 + rng() * 4
  }

  set(state: PresenceState): void {
    this.state = state
  }

  lookAt(x: number, y: number, seconds = 1.5): void {
    this.look = { x: Math.max(-1, Math.min(1, x)), y: Math.max(-1, Math.min(1, y)), until: this.t + seconds }
  }

  /** Advance by dt seconds and return the blended output. Pure apart from internal clock. */
  step(dt: number): PresenceOutput {
    this.t += dt
    const target = POSES[this.state]
    const k = 1 - Math.exp(-this.blend * dt)
    for (const key of Object.keys(target) as (keyof PresencePose)[]) {
      this.cur[key] += (target[key] - this.cur[key]) * k
    }
    if (this.t < this.look.until) {
      this.cur.lookX += (this.look.x - this.cur.lookX) * k
      this.cur.lookY += (this.look.y - this.cur.lookY) * k
    }
    // blink: rare, 140 ms
    let blink = 0
    if (this.blinkT < 0 && this.t >= this.nextBlink) this.blinkT = 0
    if (this.blinkT >= 0) {
      this.blinkT += dt
      blink = Math.sin(Math.min(1, this.blinkT / 0.14) * Math.PI)
      if (this.blinkT >= 0.14) {
        this.blinkT = -1
        this.nextBlink = this.t + 4 + this.rng() * 6
      }
    }
    const breathe = Math.sin(this.t * Math.PI * 2 * this.cur.breatheHz) * this.cur.breatheAmp
    const mouth = this.state === 'talk' ? this.voiceLevel() : 0
    return {
      ...this.cur,
      level: this.cur.level + breathe - blink * 0.08 + mouth * 0.12,
      blink,
      mouth,
      state: this.state,
    }
  }
}
