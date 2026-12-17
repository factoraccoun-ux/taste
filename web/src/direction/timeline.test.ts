import { describe, it, expect } from 'vitest'
import { Director, fill, type Moment } from './timeline'

function fakeClock() {
  let t = 0
  const q: (() => void)[] = []
  return {
    now: () => t,
    schedule: (cb: () => void) => (q.push(cb), q.length),
    cancel: () => {},
    advance(ms: number) {
      t += ms
      const cbs = q.splice(0)
      cbs.forEach((c) => c())
    },
  }
}

const M: Moment = {
  id: 'm', feel: 'test',
  cues: [
    { at: 0, dur: 100, target: 'light', to: { shift: 1 }, ease: 'linear' },
    { at: 50, target: 'line', do: 'show', text: '{n} people' },
  ],
}

describe('Director', () => {
  it('tweens values and fires actions on time', async () => {
    const c = fakeClock()
    const d = new Director(c)
    let light = { shift: 0 }
    const said: string[] = []
    d.register('light', { get: () => light, set: (v) => (light = { ...light, ...v }) })
    d.register('line', { get: () => ({}), set: () => {}, act: (cue, vars) => said.push(fill(String(cue.text), vars)) })
    const p = d.play(M, { n: 7 })
    c.advance(25)
    expect(light.shift).toBeCloseTo(0.25)
    expect(said).toEqual([])
    c.advance(30)
    expect(said).toEqual(['7 people'])
    c.advance(60)
    expect(light.shift).toBe(1)
    expect(await p).toBe(false)
  })

  it('skip jumps to the end state', async () => {
    const c = fakeClock()
    const d = new Director(c)
    let light = { shift: 0 }
    let shown = 0
    d.register('light', { get: () => light, set: (v) => (light = { ...light, ...v }) })
    d.register('line', { get: () => ({}), set: () => {}, act: () => shown++ })
    const p = d.play(M)
    c.advance(10)
    d.skip()
    expect(light.shift).toBe(1)
    expect(shown).toBe(1)
    expect(await p).toBe(true)
    // replay works
    const p2 = d.play(M)
    c.advance(200)
    expect(await p2).toBe(false)
  })
})
