/** Quality levels for phones and laptops, plus reduced motion. */
import * as store from './store'

export type Level = 'low' | 'high'

export function level(): Level {
  const q = store.get().settings.quality
  if (q !== 'auto') return q
  const nav = navigator as Navigator & { deviceMemory?: number; connection?: { saveData?: boolean; effectiveType?: string } }
  if (nav.connection?.saveData) return 'low'
  if (nav.connection?.effectiveType && /2g|3g/.test(nav.connection.effectiveType)) return 'low'
  if ((nav.deviceMemory ?? 4) < 3 || (navigator.hardwareConcurrency ?? 4) < 4) return 'low'
  return 'high'
}

export function reducedMotion(): boolean {
  const s = store.get().settings.reducedMotion
  return s ?? matchMedia('(prefers-reduced-motion: reduce)').matches
}

export function useGL(): boolean {
  return level() === 'high' && !reducedMotion()
}
