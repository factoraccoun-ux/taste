/** Live-tunable feel values. Defaults come from tuning.json; the dev panel (?dev=1) edits them. */
import defaults from './tuning.json'

export type Tuning = typeof defaults
export const tuning: Tuning = { ...defaults }

const KEY = 'taste.tuning'
try {
  const saved = globalThis.localStorage?.getItem(KEY)
  if (saved && new URLSearchParams(globalThis.location?.search).has('dev')) Object.assign(tuning, JSON.parse(saved))
} catch {
  /* ignore */
}

export function setTuning(v: Partial<Tuning>): void {
  Object.assign(tuning, v)
  try {
    globalThis.localStorage?.setItem(KEY, JSON.stringify(tuning))
  } catch {
    /* ignore */
  }
}
