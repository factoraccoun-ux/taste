import { describe, it, expect } from 'vitest'
import { validate, sniff, type Slot } from './manifest'
import man from '../../public/assets/manifest.json'

const slot: Slot = { name: 'x', kind: 'sound', path: 'a.ogg', standIn: 'synth:tick', format: ['ogg'], maxBytes: 1000, maxSeconds: 1 }

describe('asset slots', () => {
  it('every slot has a stand-in and a format', () => {
    for (const s of man.slots as Slot[]) {
      expect(s.standIn, s.name).toBeTruthy()
      expect(Array.isArray(s.format)).toBe(true)
    }
  })
  it('accepts a good file', () => {
    expect(validate(slot, { bytes: 500, ext: 'ogg', magic: 'ogg', seconds: 0.5 })).toEqual([])
  })
  it('rejects wrong format, disguised files, oversize, overlong, empty', () => {
    expect(validate(slot, { bytes: 500, ext: 'mp3' })[0]).toMatch(/not allowed/)
    expect(validate(slot, { bytes: 500, ext: 'ogg', magic: 'png' })[0]).toMatch(/really png/)
    expect(validate(slot, { bytes: 5000, ext: 'ogg' })[0]).toMatch(/bytes/)
    expect(validate(slot, { bytes: 500, ext: 'ogg', seconds: 3 })[0]).toMatch(/s >/)
    expect(validate(slot, { bytes: 0, ext: 'ogg' })[0]).toMatch(/empty/)
  })
  it('sniffs containers from magic bytes', () => {
    expect(sniff(new TextEncoder().encode('OggS....'))).toBe('ogg')
    expect(sniff(new Uint8Array([0x89, 0x50, 0x4e, 0x47]))).toBe('png')
    expect(sniff(new TextEncoder().encode('RIFF....WEBPVP8 '))).toBe('webp')
  })
})
