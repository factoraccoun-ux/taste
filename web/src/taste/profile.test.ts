import { describe as suite, expect, it } from 'vitest'
import { allTemplates, applyCorrections, describe, LEARNING_LINE, profileText } from './profile'
import { AXES, type Axis, type AxisPrefs } from './types'

function prefs(lean: Partial<Record<Axis, number>>, extra: Partial<AxisPrefs> = {}): AxisPrefs {
  return {
    lean: Object.fromEntries(AXES.map((a) => [a, lean[a] ?? 0])) as Record<Axis, number>,
    confidence: Object.fromEntries(AXES.map((a) => [a, 0.8])) as Record<Axis, number>,
    level: Object.fromEntries(AXES.map((a) => [a, 0.5])) as Record<Axis, number>,
    types: {},
    studios: {},
    materials: {},
    signals: 60,
    corrected: {},
    muted: [],
    ...extra,
  }
}

const texts = (p: AxisPrefs) => describe(p).sentences.map((s) => s.text)

suite('taste profile', () => {
  it('says it is still learning with few signals', () => {
    const p = describe(prefs({ weight: 0.6 }, { signals: 4 }))
    expect(p.learning).toBe(true)
    expect(p.sentences[0].text).toBe(LEARNING_LINE)
    expect(p.sentences.length).toBeLessThanOrEqual(2)
    expect(p.sentences.slice(1).every((s) => s.tentative)).toBe(true)
  })

  it('pairs axes into one human phrase', () => {
    expect(texts(prefs({ weight: 0.6, softness: 0.5 }))).toContain('You like heavy things that look soft.')
    expect(texts(prefs({ warmth: 0.5, vivid: -0.45 }))).toContain('Warm colours, never loud.')
    expect(texts(prefs({ light: -0.5, shine: 0.4 }))).toContain('Dark things that catch the light.')
  })

  it('falls back to one axis when there is no partner', () => {
    expect(texts(prefs({ precious: 0.6 }))).toContain('You stop for precious things.')
  })

  it('names kinds of things, materials and studios in words', () => {
    const t = texts(prefs({ weight: 0.5, softness: 0.5 }, { types: { mug: 0.6, lamp: 0.5, ring: -0.2 }, materials: { brass: 0.5 }, studios: { halde: 0.45 } }))
    expect(t).toContain('Mugs and lamps hold you longest.')
    expect(t).toContain('You stop for brass.')
    expect(t).toContain('You keep stopping at Halde.')
  })

  it('writes 3 to 5 sentences once it knows enough', () => {
    for (const lean of [{ weight: 0.6 }, { weight: 0.6, softness: 0.6, warmth: 0.5, vivid: -0.5, era: -0.5, organic: 0.5, precious: 0.4 }]) {
      const n = describe(prefs(lean, { types: { mug: 0.6 }, materials: { brass: 0.5 }, studios: { halde: 0.5 } })).sentences.length
      expect(n).toBeGreaterThanOrEqual(3)
      expect(n).toBeLessThanOrEqual(5)
    }
  })

  it('marks weak evidence as an early guess', () => {
    const p = describe(prefs({ weight: 0.18 }))
    const s = p.sentences.find((x) => x.text === 'You like things with real weight.')
    expect(s?.tentative).toBe(true)
  })

  it('is never about the person, only about things', () => {
    const banned = /\b(you are|you're|mood|feel|feeling|lonely|sad|happy|body|weight loss|money|rich|poor|cheap|afford|income|age|old person|young|gender|woman|man|men|women|single|married|religio|politic|health|diet|anxious|stress)\b/i
    for (const t of allTemplates()) expect(t, t).not.toMatch(banned)
  })

  it('a correction changes the sentence and is remembered', () => {
    const p = prefs({ weight: 0.6, softness: 0.5 })
    const s = describe(p).sentences.find((x) => x.text === 'You like heavy things that look soft.')!
    const q = applyCorrections(p, s.corrections)
    const after = texts(q)
    expect(after).not.toContain('You like heavy things that look soft.')
    expect(after.some((t) => t.startsWith('Noted: not so'))).toBe(true)
    expect(q.lean.weight).toBeLessThan(0)
    expect(p.lean.weight).toBe(0.6) // pure
  })

  it('muting a material removes it', () => {
    const p = prefs({ weight: 0.5 }, { materials: { brass: 0.6 } })
    const s = describe(p).sentences.find((x) => x.text === 'You stop for brass.')!
    expect(texts(applyCorrections(p, s.corrections))).not.toContain('You stop for brass.')
  })

  it('a corrected claim only comes back on strong new evidence', () => {
    const p = prefs({ weight: 0.35 }, { corrected: { weight: 1 } })
    expect(texts(p)).not.toContain('You like things with real weight.')
    expect(texts(prefs({ weight: 0.7 }, { corrected: { weight: 1 } }))).toContain('You like things with real weight.')
  })

  it('profileText joins the sentences for a share card', () => {
    expect(profileText(prefs({ weight: 0.6, softness: 0.5 }))).toMatch(/^You like heavy things that look soft\./)
  })
})
