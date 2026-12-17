/** The collection: rendered imaginary things, loaded from /catalogue.json (written by art/pipeline.py). */
export type Axis =
  | 'weight' | 'softness' | 'warmth' | 'vivid' | 'light'
  | 'ornament' | 'shine' | 'era' | 'organic' | 'precious'

export const AXES: Axis[] = ['weight', 'softness', 'warmth', 'vivid', 'light', 'ornament', 'shine', 'era', 'organic', 'precious']

export interface CatItem {
  id: string
  type: string
  typeLabel: string
  studio: string
  studioName: string
  name: string
  label: string
  pov: string
  features: Record<Axis, number>
  surface: string
  colours: string[]
  describe: string
  score: number
  generation: number
  parents: string[]
  img: { s: string; l: string; t?: string; frames?: number }
  edge: { top?: string; bottom?: string; bl?: string; br?: string }
  materials?: string[]
  box?: number[] // object bounds in image uv (x0, y0, x1, y1), top-left origin
  live?: boolean // bred and rendered during this session
}

let cache: CatItem[] | null = null

export async function loadCatalogue(url = `${import.meta.env.BASE_URL}catalogue.json`): Promise<CatItem[]> {
  if (cache) return cache
  const res = await fetch(url)
  if (!res.ok) throw new Error(`catalogue ${res.status}`)
  cache = (await res.json()) as CatItem[]
  return cache
}

export function addItems(items: CatItem[]): void {
  if (!cache) cache = []
  for (const it of items) if (!cache.some((c) => c.id === it.id)) cache.push(it)
}

export function byId(id: string): CatItem | undefined {
  return cache?.find((c) => c.id === id)
}

export function src(path: string): string {
  if (/^(https?:|data:|blob:|\/)/.test(path)) return path
  return `${import.meta.env.BASE_URL}${path}`
}

const loaded = new Set<string>()
export function preload(path: string): Promise<void> {
  const url = src(path)
  if (loaded.has(url)) return Promise.resolve()
  return new Promise((resolve) => {
    const im = new Image()
    im.decoding = 'async'
    im.onload = im.onerror = () => {
      loaded.add(url)
      resolve()
    }
    im.src = url
  })
}
