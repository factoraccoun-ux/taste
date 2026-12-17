import { describe, it, expect } from 'vitest'
import { nextDrop } from './drop'

describe('drop timing', () => {
  it('is the next Sunday at 19:00', () => {
    const d = nextDrop(new Date(2026, 11, 17, 12, 0)) // Thu 17 Dec 2026
    expect(d.getDay()).toBe(0)
    expect(d.getHours()).toBe(19)
    expect(d.getDate()).toBe(20)
  })
  it('rolls over after the drop has opened', () => {
    const d = nextDrop(new Date(2026, 11, 20, 20, 0))
    expect(d.getDate()).toBe(27)
  })
})
