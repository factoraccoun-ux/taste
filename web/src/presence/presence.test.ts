import { describe, it, expect } from 'vitest'
import { Presence, POSES } from './presence'

describe('Presence', () => {
  it('blends smoothly toward the new state', () => {
    const p = new Presence(() => 0.5)
    p.set('react')
    const a = p.step(0.05)
    expect(a.warmth).toBeGreaterThan(POSES.idle.warmth)
    expect(a.warmth).toBeLessThan(POSES.react.warmth)
    let o = a
    for (let i = 0; i < 200; i++) o = p.step(0.05)
    expect(o.warmth).toBeCloseTo(POSES.react.warmth, 2)
  })

  it('blinks now and then', () => {
    const p = new Presence(() => 0.5)
    let blinks = 0
    for (let i = 0; i < 2000; i++) if (p.step(1 / 60).blink > 0.5) blinks++
    expect(blinks).toBeGreaterThan(0)
  })

  it('follows the voice level while talking only', () => {
    const p = new Presence(() => 0.99)
    p.voiceLevel = () => 1
    expect(p.step(0.016).mouth).toBe(0)
    p.set('talk')
    expect(p.step(0.016).mouth).toBe(1)
  })

  it('looks at things for a while', () => {
    const p = new Presence(() => 0.99)
    p.lookAt(1, 0, 2)
    let o = p.step(0.1)
    for (let i = 0; i < 15; i++) o = p.step(0.1)
    expect(o.lookX).toBeGreaterThan(0.5)
  })
})
