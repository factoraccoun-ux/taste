/**
 * Tuning panel (development only: add ?dev=1). Change timing, light and feel live, replay the
 * moment you're tuning, then save to a file. With `npm run dev` the save writes straight into
 * src/dev/tuning.json (and art/blender/look.json for light); otherwise it downloads the JSON.
 */
import { tuning, setTuning, type Tuning } from './tuning-values'
import moments from '../direction/moments.json'

interface Hooks {
  replay: () => void
  skip: () => void
  info: () => string
}

const RANGES: Record<keyof Tuning, [number, number, number] | null> = {
  stopAfterMs: [300, 3000, 50],
  skipMs: [200, 2000, 50],
  momentSpeed: [0.25, 3, 0.05],
  stageTop: [0.35, 0.65, 0.01],
  lightShift: [0, 2, 0.05],
  snapSmooth: null,
}

export function mountPanel(h: Hooks): void {
  const el = document.createElement('aside')
  el.setAttribute('aria-label', 'Tuning panel (development)')
  el.style.cssText = 'position:fixed;right:0;top:0;bottom:0;width:300px;z-index:100;background:#0e0d0cf2;border-left:1px solid var(--hair);padding:56px 16px 16px;overflow:auto;font:11px var(--mono);color:var(--ink);transform:translateX(284px);transition:transform .3s'
  const toggle = document.createElement('button')
  toggle.textContent = 'TUNE'
  toggle.style.cssText = 'position:absolute;left:0;top:50%;writing-mode:vertical-rl;padding:8px 2px;letter-spacing:.1em;color:var(--brass)'
  toggle.onclick = () => (el.style.transform = el.style.transform ? '' : 'translateX(284px)')
  el.append(toggle)
  const rows = document.createElement('div')
  for (const [k, r] of Object.entries(RANGES) as [keyof Tuning, [number, number, number] | null][]) {
    if (!r) continue
    const row = document.createElement('label')
    row.style.cssText = 'display:grid;gap:4px;margin:0 0 14px 14px'
    const val = document.createElement('span')
    val.textContent = `${k}: ${tuning[k]}`
    const inp = document.createElement('input')
    inp.type = 'range'
    ;[inp.min, inp.max, inp.step] = r.map(String)
    inp.value = String(tuning[k])
    inp.oninput = () => {
      setTuning({ [k]: Number(inp.value) } as Partial<Tuning>)
      val.textContent = `${k}: ${inp.value}`
    }
    row.append(val, inp)
    rows.append(row)
  }
  const feel = document.createElement('div')
  feel.style.cssText = 'margin:8px 0 14px 14px;color:var(--ink-dim);line-height:1.5'
  feel.innerHTML = Object.values(moments as Record<string, { id?: string; feel?: string }>)
    .filter((m) => m.id)
    .map((m) => `<p style="margin-bottom:8px"><b style="color:var(--ink)">${m.id}</b> — ${m.feel}</p>`)
    .join('')
  const btns = document.createElement('div')
  btns.style.cssText = 'display:flex;gap:10px;flex-wrap:wrap;margin-left:14px'
  const mk = (t: string, fn: () => void) => {
    const b = document.createElement('button')
    b.textContent = t
    b.style.cssText = 'border:1px solid var(--hair);padding:8px 10px;letter-spacing:.08em'
    b.onclick = fn
    btns.append(b)
  }
  mk('REPLAY STOP', h.replay)
  mk('SKIP', h.skip)
  mk('SAVE', () => void save())
  const info = document.createElement('pre')
  info.style.cssText = 'margin:14px 0 0 14px;white-space:pre-wrap;color:var(--ink-faint)'
  setInterval(() => (info.textContent = h.info()), 1000)
  el.append(rows, feel, btns, info)
  document.body.append(el)
}

async function save(): Promise<void> {
  const body = JSON.stringify(tuning, null, 2)
  try {
    const r = await fetch('/__tuning', { method: 'POST', body })
    if (r.ok) return void alert('Saved to src/dev/tuning.json')
  } catch {
    /* no dev server: download instead */
  }
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([body], { type: 'application/json' }))
  a.download = 'tuning.json'
  a.click()
}
