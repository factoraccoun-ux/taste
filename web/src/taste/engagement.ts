import type { Signal } from './types'

/**
 * Turning implicit behaviour into one number. There is no like button.
 *
 *   d      = dwell, capped at CAP_MS (20 s). A dwell over IDLE_MS (60 s) is treated as
 *            IDLE_AS_MS (4 s): the phone was probably put down, so it is weak evidence.
 *   linger = clamp( log2(d / GLANCE_MS) / 3 , -1, 1 )
 *            GLANCE_MS = 1.5 s is a neutral look (0). 12 s is the most a single view can
 *            say (+1). 190 ms is a flick (-1). Log scale: going from 1 s to 2 s means as
 *            much as going from 5 s to 10 s.
 *   raw    = linger
 *            + RETURN_BONUS (0.6)  if they scrolled back to it (the strongest signal)
 *            + ZOOM_BONUS   (0.45) if they looked closer
 *   skip   : if they flicked past on purpose, raw = min(linger, 0) - SKIP_PENALTY (0.5)
 *            plus any return/zoom bonus (a skip followed by a return is a change of mind).
 *   score  = tanh(1.2 * raw), in (-1, 1). Saturates so one long stare cannot dominate.
 *
 * Positive means "this held them", negative means "this did not".
 */
export const ENGAGEMENT = {
  GLANCE_MS: 1500,
  CAP_MS: 20000,
  IDLE_MS: 60000,
  IDLE_AS_MS: 4000,
  RETURN_BONUS: 0.6,
  ZOOM_BONUS: 0.45,
  SKIP_PENALTY: 0.5,
  GAIN: 1.2,
} as const

export function lingerTerm(dwellMs: number): number {
  const E = ENGAGEMENT
  let d = dwellMs > E.IDLE_MS ? E.IDLE_AS_MS : Math.min(dwellMs, E.CAP_MS)
  d = Math.max(d, 50)
  return Math.max(-1, Math.min(1, Math.log2(d / E.GLANCE_MS) / 3))
}

export function engagement(s: Pick<Signal, 'dwellMs' | 'returned' | 'zoomed' | 'skipped'>): number {
  const E = ENGAGEMENT
  const linger = lingerTerm(s.dwellMs)
  let raw = s.skipped ? Math.min(linger, 0) - E.SKIP_PENALTY : linger
  if (s.returned) raw += E.RETURN_BONUS
  if (s.zoomed) raw += E.ZOOM_BONUS
  return Math.tanh(E.GAIN * raw)
}
