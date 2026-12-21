/**
 * The drop: a weekly moment. Things that crossed the line (enough simulated people want them)
 * are announced together on Sunday evening. Ordering is a mock, clearly marked.
 */
import { loadCatalogue, src, type CatItem } from '../catalogue'
import { crossed, hash, lineFor, wantCount } from '../crowd'
import { esc } from '../feed/feed'

export const DROP_DAY = 0 // Sunday
export const DROP_HOUR = 19

export function nextDrop(now = new Date()): Date {
  const d = new Date(now)
  d.setHours(DROP_HOUR, 0, 0, 0)
  const add = (DROP_DAY - d.getDay() + 7) % 7
  d.setDate(d.getDate() + add)
  if (d <= now) d.setDate(d.getDate() + 7)
  return d
}

export function weekIndex(now = new Date()): number {
  const last = new Date(nextDrop(now).getTime() - 7 * 864e5)
  return Math.floor(last.getTime() / (7 * 864e5))
}

/** This week's drop: up to 6 crossed items, chosen deterministically per week, spread across types. */
export function dropItems(all: CatItem[], week = weekIndex()): CatItem[] {
  const pool = all.filter(crossed).sort((a, b) => (hash(a.id + week) % 997) - (hash(b.id + week) % 997))
  const out: CatItem[] = []
  const types = new Set<string>()
  for (const it of pool) {
    if (out.length >= 6) break
    if (types.has(it.type) && pool.length > 12) continue
    types.add(it.type)
    out.push(it)
  }
  for (const it of pool) if (out.length < 6 && !out.includes(it)) out.push(it)
  return out
}

function until(d: Date): string {
  const ms = d.getTime() - Date.now()
  const h = Math.floor(ms / 36e5)
  const days = Math.floor(h / 24)
  return days > 0 ? `${days} day${days > 1 ? 's' : ''}, ${h % 24} hour${h % 24 === 1 ? '' : 's'}` : `${h} hours`
}

export async function renderDrop(root: HTMLElement, back: () => void, onReveal: () => void): Promise<void> {
  const all = await loadCatalogue()
  const items = dropItems(all)
  const nd = nextDrop()
  const page = document.createElement('section')
  page.className = 'page drop'
  page.setAttribute('aria-label', "This week's drop")
  page.innerHTML = `
    <button class="link back" data-back>Back to the room</button>
    <div class="wrap">
      <p class="label">The drop · week ${weekIndex() % 52 + 1}</p>
      <h1 style="margin-top:12px">${items.length} things<br>crossed the line.</h1>
      <p class="body">When enough people want the same imaginary thing, it gets made. These passed their line this week. The next drop opens ${nd.toLocaleDateString('en-GB', { weekday: 'long' })} at ${DROP_HOUR}:00, in ${until(nd)}.</p>
      <p class="label" style="margin-top:10px">Simulated people · mock ordering</p>
      <div style="margin-top:26px;display:grid;gap:44px">
      ${items
        .map((it, n) => {
          const w = wantCount(it)
          const l = lineFor(it)
          return `<a href="#/item/${it.id}" class="dropitem" style="display:block" aria-label="${esc(it.name)}, ${w} of ${l}">
            <div style="position:relative;margin:0 -22px"><img src="${src(it.img.l)}" alt="" style="width:100%;display:block;aspect-ratio:4/5;object-fit:cover" loading="lazy"><span style="position:absolute;left:22px;bottom:14px;font-family:var(--serif);font-size:64px;line-height:1;color:rgba(237,231,221,.9)">${n + 1}<span style="font-size:22px;color:rgba(237,231,221,.5)"> / ${items.length}</span></span></div>
            <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:12px;gap:12px">
              <span style="font-family:var(--serif);font-size:28px;line-height:1">${esc(it.name)}</span>
              <span class="label" style="color:var(--brass);white-space:nowrap">${w.toLocaleString('en-GB')} / ${l.toLocaleString('en-GB')}</span>
            </div>
            <p class="label" style="margin-top:6px">${esc(it.studioName)} · ${esc(it.label)}</p>
          </a>`
        })
        .join('')}
      </div>
    </div>`
  root.append(page)
  page.querySelector('[data-back]')!.addEventListener('click', back)
  onReveal()
}
