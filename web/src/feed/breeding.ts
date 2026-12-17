/**
 * Steering: the next designs are bred from what you lingered on.
 * When the local server is running (server/app.py) it breeds children from your strongest
 * signals and renders them with Blender; they enter your feed marked "Bred from what you
 * stopped for". Without the server, the taste model's own breeding (nearest catalogue item to a
 * bred target) stands in.
 */
import { addItems, type CatItem } from '../catalogue'
import type { SignalRec } from '../store'
import type { Feed } from './feed'
import type { Picker } from './picker'

const strong = (s: SignalRec) => !s.skipped && (s.dwellMs > 2500 || s.zoomed || s.returned)

export interface BreedStatus {
  server: boolean
  jobs: number
  bred: number
  lastError?: string
}

export const status: BreedStatus = { server: false, jobs: 0, bred: 0 }

export function startBreeding(feed: Feed, picker: Picker, every = 4): void {
  const liked: { id: string; w: number }[] = []
  let sinceLast = 0
  let busy = false
  void fetch('/api/health')
    .then((r) => (status.server = r.ok))
    .catch(() => (status.server = false))

  feed.onSignal = (item: CatItem, s: SignalRec) => {
    if (!strong(s)) return
    liked.push({ id: item.id, w: s.dwellMs / 1000 + (s.zoomed ? 3 : 0) + (s.returned ? 2 : 0) })
    sinceLast++
    if (!status.server || busy || sinceLast < every) return
    sinceLast = 0
    busy = true
    const parents = liked.slice(-8).sort((a, b) => b.w - a.w).slice(0, 4)
    void breed(parents)
      .then((items) => {
        if (items.length) {
          addItems(items)
          picker.addPool(items, true)
          status.bred += items.length
        }
      })
      .catch((e) => (status.lastError = String(e)))
      .finally(() => (busy = false))
  }
}

async function breed(parents: { id: string; w: number }[]): Promise<CatItem[]> {
  const r = await fetch('/api/breed', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ parents, n: 3 }),
  })
  if (!r.ok) throw new Error(`breed ${r.status}`)
  const { job } = (await r.json()) as { job: string }
  status.jobs++
  for (let i = 0; i < 90; i++) {
    await new Promise((res) => setTimeout(res, 2000))
    const j = (await (await fetch(`/api/jobs/${job}`)).json()) as { done: boolean; items: CatItem[] }
    if (j.done) return j.items
  }
  return []
}
