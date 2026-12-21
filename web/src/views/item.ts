/** A page per item: the photograph large, the wall label in full, the line it needs to cross. */
import { byId, loadCatalogue, src, type CatItem } from '../catalogue'
import { crossed, lineFor, SIMULATED_LABEL, stoppedCount, wantCount } from '../crowd'
import { esc } from '../feed/feed'
import * as store from '../store'

export async function renderItem(root: HTMLElement, id: string, back: () => void): Promise<void> {
  const all = await loadCatalogue()
  const item = byId(id)
  const page = document.createElement('section')
  page.className = 'page item'
  page.setAttribute('aria-label', item ? item.name : 'Not found')
  if (!item) {
    page.innerHTML = `<div class="wrap"><h1>Not here.</h1><p class="body">This thing doesn't exist — even by our standards.</p></div>`
    root.append(page)
    return
  }
  const reserved = store.get().reserved.includes(item.id)
  const want = wantCount(item) + (reserved ? 1 : 0)
  const line = lineFor(item)
  const parents = item.parents.map((p) => byId(p)).filter(Boolean) as CatItem[]
  const siblings = all.filter((x) => x.studio === item.studio && x.id !== item.id).slice(0, 8)
  page.innerHTML = `
    <button class="link back" data-back>Close</button>
    <div class="wrap">
      <figure class="hero" style="background:${item.edge?.bottom ?? '#000'}">
        <img src="${src(item.img.l)}" alt="${esc(item.name)}, ${esc(item.label)}">
        ${item.img.t ? `<canvas aria-hidden="true"></canvas>` : ''}
      </figure>
      <p class="label" style="margin-top:22px">${esc(item.studioName)} · ${esc(item.typeLabel)}${item.img.t ? ' · drag to turn' : ''}</p>
      <h1 style="margin-top:10px">${esc(item.name)}</h1>
      <p class="lede">A ${esc(item.describe)} ${esc(item.typeLabel.toLowerCase())} in ${esc(item.label)}.</p>

      <h2>The line</h2>
      <p class="lede">${want >= line ? `${want.toLocaleString('en-GB')} reserved. The line was ${line.toLocaleString('en-GB')}.` : `${want.toLocaleString('en-GB')} reserved. ${(line - want).toLocaleString('en-GB')} more and it gets made.`}</p>
      <p class="body">${stoppedCount(item).toLocaleString('en-GB')} stopped here. A maker needs ${line.toLocaleString('en-GB')} reservations to produce a first run.</p>
      <div class="meter" role="img" aria-label="${want} reserved, line at ${line}"><i style="width:${Math.min(100, (want / Math.max(want, line)) * 100)}%"></i><b style="left:${(line / Math.max(want, line)) * 100}%"></b></div>
      <p class="label">${SIMULATED_LABEL}</p>
      ${crossed(item) ? `<p class="lede" style="color:var(--brass)">Crossed the line. In this week's drop.</p>` : ''}
      <button class="action" data-reserve style="width:100%;justify-content:center;padding:19px" ${reserved ? 'aria-pressed="true"' : ''}>${reserved ? 'Your name is down' : 'Put my name down'}<span class="sr"> (mock)</span></button>
      <p class="label" style="margin-top:10px">Mock · nothing is charged or made · you'd pay only if it crosses the line</p>

      <h2>Studio</h2>
      <p class="lede" style="font-style:italic">“${esc(item.pov)}”</p>
      <p class="body">${esc(item.studioName)} is one of twelve imaginary studios. Each has a point of view; the engine designs in its voice.</p>

      <h2>Wall label</h2>
      <dl class="facts">
        <dt>Object</dt><dd>${esc(item.typeLabel)}</dd>
        <dt>Material</dt><dd>${esc(item.label)}</dd>
        <dt>Colour</dt><dd>${item.colours.map((c) => `<span style="display:inline-block;width:11px;height:11px;background:${c};margin-right:6px;vertical-align:-1px;box-shadow:inset 0 0 0 1px var(--hair)"></span>`).join('')}</dd>
        <dt>Design</dt><dd>No. ${esc(item.id)} · generation ${item.generation}</dd>
        ${parents.length ? `<dt>Bred from</dt><dd>${parents.map((p) => `<a href="#/item/${p.id}" style="border-bottom:1px solid var(--hair)">${esc(p.name)}</a>`).join(' × ')}</dd>` : ''}
        <dt>Exists</dt><dd>Not yet. Rendered, not made.</dd>
      </dl>

      ${siblings.length ? `<h2>Also from ${esc(item.studioName)}</h2><div class="strip">${siblings.map((s) => `<a href="#/item/${s.id}" style="background-image:url(${src(s.img.s)})" aria-label="${esc(s.name)}"><span>${esc(s.name)}</span></a>`).join('')}</div>` : ''}
    </div>`
  root.append(page)
  page.querySelector('[data-back]')!.addEventListener('click', back)
  page.querySelector('[data-reserve]')!.addEventListener('click', (e) => {
    store.update((s) => {
      if (!s.reserved.includes(item.id)) s.reserved.push(item.id)
    })
    ;(e.currentTarget as HTMLButtonElement).innerHTML = 'Your name is down<span class="sr"> (mock)</span>'
  })
  if (item.img.t && item.img.frames) turnable(page.querySelector('.hero canvas') as HTMLCanvasElement, src(item.img.t), item.img.frames)
}

/** Drag (or arrow keys) to turn through the pre-rendered frames. */
function turnable(canvas: HTMLCanvasElement, url: string, frames: number): void {
  const im = new Image()
  im.onload = () => {
    const fw = im.naturalWidth / frames
    canvas.width = fw
    canvas.height = im.naturalHeight
    const ctx = canvas.getContext('2d')!
    let f = 0
    const draw = () => ctx.drawImage(im, Math.round(f) * fw, 0, fw, im.naturalHeight, 0, 0, fw, im.naturalHeight)
    draw()
    let x0 = 0
    let f0 = 0
    canvas.style.touchAction = 'pan-y'
    canvas.addEventListener('pointerdown', (e) => {
      x0 = e.clientX
      f0 = f
      canvas.setPointerCapture(e.pointerId)
    })
    canvas.addEventListener('pointermove', (e) => {
      if (!canvas.hasPointerCapture(e.pointerId)) return
      f = Math.max(0, Math.min(frames - 1, f0 + ((e.clientX - x0) / canvas.clientWidth) * frames * 1.4))
      draw()
    })
    canvas.tabIndex = 0
    canvas.setAttribute('role', 'slider')
    canvas.setAttribute('aria-label', 'Turn the object')
    canvas.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight') f = Math.min(frames - 1, f + 1)
      if (e.key === 'ArrowLeft') f = Math.max(0, f - 1)
      draw()
    })
  }
  im.src = url
}
