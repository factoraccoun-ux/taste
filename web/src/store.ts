/**
 * Everything Taste knows about you lives here, on your device (localStorage).
 * You can see it, export it and reset it from the profile page. Nothing is sent anywhere
 * except item ids to the local breeding server when one is running.
 */
export interface SignalRec {
  itemId: string
  dwellMs: number
  returned?: boolean
  zoomed?: boolean
  skipped?: boolean
  t: number
}

export interface ProfileSnapshot {
  t: number
  sentences: string[]
}

export interface Settings {
  sound: boolean
  captions: boolean
  reducedMotion: boolean | null // null = follow the system
  quality: 'auto' | 'low' | 'high'
  sessionLength: number // items before the natural end of a session
}

export interface State {
  v: 1
  signals: SignalRec[]
  seen: string[]
  corrections: { c: import('./taste').Correction; sentence: string; t: number }[] // "that's not me"
  history: ProfileSnapshot[]
  sessions: { start: number; end?: number; items: number }[]
  reserved: string[] // mock reservations
  settings: Settings
}

const KEY = 'taste.v1'

export function fresh(): State {
  return {
    v: 1,
    signals: [],
    seen: [],
    corrections: [],
    history: [],
    sessions: [],
    reserved: [],
    settings: { sound: true, captions: true, reducedMotion: null, quality: 'auto', sessionLength: 40 },
  }
}

let state: State = load()
const listeners = new Set<(s: State) => void>()

function load(): State {
  try {
    const raw = globalThis.localStorage?.getItem(KEY)
    if (!raw) return fresh()
    const s = JSON.parse(raw) as State
    return { ...fresh(), ...s, settings: { ...fresh().settings, ...s.settings } }
  } catch {
    return fresh()
  }
}

let saveTimer: ReturnType<typeof setTimeout> | null = null
function save(): void {
  if (saveTimer) return
  saveTimer = setTimeout(() => {
    saveTimer = null
    try {
      globalThis.localStorage?.setItem(KEY, JSON.stringify(state))
    } catch {
      /* storage full or blocked: keep working in memory */
    }
  }, 250)
}

export function get(): State {
  return state
}

export function update(fn: (s: State) => void): void {
  fn(state)
  save()
  for (const l of listeners) l(state)
}

export function subscribe(fn: (s: State) => void): () => void {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

export function reset(): void {
  const settings = state.settings
  state = fresh()
  state.settings = settings
  try {
    globalThis.localStorage?.removeItem(KEY)
  } catch {
    /* ignore */
  }
  save()
  for (const l of listeners) l(state)
}

export function exportJson(): string {
  return JSON.stringify(
    {
      about: 'Everything Taste stored about you, on this device only. Signals are implicit: how long you stopped on each thing, whether you came back to it, opened it, or skipped it.',
      exportedAt: new Date().toISOString(),
      ...state,
    },
    null,
    2,
  )
}
