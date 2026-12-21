/** Your taste: the profile in plain words, its history, a share card, and your data. */
import { byId, loadCatalogue, src, type CatItem } from '../catalogue'
import { esc } from '../feed/feed'
import type { Picker } from '../feed/picker'
import * as store from '../store'
import { describe, type Profile } from '../taste'
import { makeShareCard } from './sharecard'

export function currentProfile(picker: Picker): Profile {
  return describe(picker.snapshot())
}

/** Remember the profile when its words change, so you can see how your taste moved. */
export function snapshotHistory(picker: Picker): void {
  const p = currentProfile(picker)
  if (p.learning) return
  const sentences = p.sentences.map((s) => s.text)
  const last = store.get().history.at(-1)
  if (last && last.sentences.join('|') === sentences.join('|')) return
  store.update((s) => s.history.push({ t: Date.now(), sentences }))
}

function topItems(n: number): CatItem[] {
  const score = new Map<string, number>()
  for (const s of store.get().signals) {
    const e = (s.skipped ? -1 : Math.min(8000, s.dwellMs) / 1000) + (s.returned ? 2 : 0) + (s.zoomed ? 3 : 0)
    score.set(s.itemId, (score.get(s.itemId) ?? 0) + e)
  }
  return [...score.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([id]) => byId(id))
    .filter((x): x is CatItem => !!x)
    .slice(0, n)
}

export async function renderProfile(root: HTMLElement, picker: Picker, back: () => void, rerender: () => void): Promise<void> {
  await loadCatalogue()
  snapshotHistory(picker)
  const st = store.get()
  const prof = currentProfile(picker)
  const held = topItems(10)
  const page = document.createElement('section')
  page.className = 'page profile'
  page.setAttribute('aria-label', 'Your taste')
  const n = st.signals.length
  const history = st.history.slice(-6).reverse()
  page.innerHTML = `
    <button class="link back" data-back>Back to the room</button>
    <div class="wrap">
      <p class="label">Your taste · from ${n} thing${n === 1 ? '' : 's'} you looked at</p>
      <h1 style="margin-top:12px">${prof.learning ? 'Still learning.' : 'This is what<br>stops you.'}</h1>
      ${held.length ? `<p class="label" style="margin:22px 0 10px">What held you longest</p><div class="strip">${held.map((s) => `<a href="#/item/${s.id}" style="background-image:url(${src(s.img.s)})" aria-label="${esc(s.name)}"><span>${esc(s.name)}</span></a>`).join('')}</div>` : ''}
      <div class="sentences" role="list">
        ${prof.sentences
          .map(
            (s, i) => `<div class="sentence" role="listitem" data-i="${i}" ${s.tentative ? 'style="opacity:.72"' : ''}>
              <p>${esc(s.text)}</p>
              ${s.corrections.length ? `<button class="link" data-wrong="${i}" aria-label="That's not me: ${esc(s.text)}">Not me</button>` : '<span></span>'}
            </div>`,
          )
          .join('')}
      </div>
      <p class="body">Written from what you did, not what you said: how long you stopped, what you came back to, what you opened, what you flicked past. If a line is wrong, say so and it changes.</p>


      ${history.length > 1 ? `<h2>How it moved</h2>${history.map((h) => `<div style="padding:12px 0;border-bottom:1px solid var(--hair)"><p class="label">${new Date(h.t).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}</p><p class="body" style="color:var(--ink)">${h.sentences.map(esc).join(' ')}</p></div>`).join('')}` : ''}

      <h2>Share</h2>
      <p class="body">A card with your words and three things that held you. It is made on your device; nothing is posted.</p>
      <button class="action quiet" data-share ${prof.learning ? 'disabled style="opacity:.4"' : ''}>Make the card</button>
      <div data-card style="margin-top:18px"></div>

      <h2>Your data</h2>
      <p class="body">Everything Taste knows about you is on this device: ${n} signals, ${st.corrections.length} corrections, ${st.history.length} snapshots, ${st.reserved.length} mock reservations. No account. No tracking pixels. Sessions end on their own after ${st.settings.sessionLength} things.</p>
      <div style="display:flex;gap:22px;flex-wrap:wrap;margin-top:10px">
        <button class="link" data-see>See all of it</button>
        <button class="link" data-export>Export as JSON</button>
        <button class="link" data-reset style="color:var(--brass)">Reset everything</button>
      </div>
      <pre data-raw hidden style="margin-top:14px;max-height:50vh;overflow:auto;font-size:10.5px;line-height:1.5;color:var(--ink-dim);white-space:pre-wrap;border-top:1px solid var(--hair);padding-top:12px"></pre>

      <h2>Settings</h2>
      <div style="display:grid;gap:4px">
        ${toggle('sound', 'Sound', st.settings.sound)}
        ${toggle('captions', 'Captions', st.settings.captions)}
        ${toggle('reducedMotion', 'Reduce motion', st.settings.reducedMotion ?? matchMedia('(prefers-reduced-motion: reduce)').matches)}
        <label class="link" style="display:flex;justify-content:space-between;border-bottom:1px solid var(--hair)">Quality
          <select data-quality style="background:none;color:var(--ink);border:0;font:inherit;text-transform:uppercase">
            ${['auto', 'low', 'high'].map((q) => `<option value="${q}" ${st.settings.quality === q ? 'selected' : ''}>${q}</option>`).join('')}
          </select></label>
      </div>
      <h2>Honesty</h2>
      <p class="body">Nothing here exists yet. Every object is designed and rendered by Taste's engine. The "people who stopped" and reservation counts come from simulated people, not real ones. Ordering is a mock.</p>
    </div>`
  root.append(page)
  page.querySelector('[data-back]')!.addEventListener('click', back)
  page.querySelectorAll<HTMLButtonElement>('[data-wrong]').forEach((b) =>
    b.addEventListener('click', () => {
      const s = prof.sentences[Number(b.dataset.wrong)]
      for (const c of s.corrections) picker.correct(c)
      store.update((st2) => {
        for (const c of s.corrections) st2.corrections.push({ c, sentence: s.text, t: Date.now() })
      })
      rerender()
    }),
  )
  page.querySelector('[data-share]')!.addEventListener('click', async () => {
    const holder = page.querySelector('[data-card]') as HTMLElement
    holder.innerHTML = '<p class="label">Making…</p>'
    const url = await makeShareCard(prof.sentences.filter((s) => !s.tentative).map((s) => s.text).slice(0, 4), held.slice(0, 3))
    holder.innerHTML = `<img src="${url}" alt="Your taste card" style="width:100%;max-width:420px;display:block"><a class="link" download="my-taste.png" href="${url}" style="display:inline-block;margin-top:10px">Save image</a>`
  })
  page.querySelector('[data-see]')!.addEventListener('click', () => {
    const pre = page.querySelector('[data-raw]') as HTMLElement
    pre.hidden = !pre.hidden
    pre.textContent = store.exportJson()
  })
  page.querySelector('[data-export]')!.addEventListener('click', () => {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([store.exportJson()], { type: 'application/json' }))
    a.download = 'taste-data.json'
    a.click()
  })
  page.querySelector('[data-reset]')!.addEventListener('click', () => {
    if (!confirm('Forget everything Taste has learned about you? This cannot be undone.')) return
    store.reset()
    location.hash = '#/'
    location.reload()
  })
  page.querySelectorAll<HTMLInputElement>('[data-setting]').forEach((inp) =>
    inp.addEventListener('change', () => {
      store.update((s) => ((s.settings as unknown as Record<string, boolean>)[inp.dataset.setting!] = inp.checked))
      document.dispatchEvent(new CustomEvent('taste:settings'))
    }),
  )
  page.querySelector<HTMLSelectElement>('[data-quality]')!.addEventListener('change', (e) => {
    store.update((s) => (s.settings.quality = (e.target as HTMLSelectElement).value as 'auto'))
    document.dispatchEvent(new CustomEvent('taste:settings'))
  })
}

function toggle(key: string, label: string, on: boolean): string {
  return `<label class="link" style="display:flex;justify-content:space-between;border-bottom:1px solid var(--hair);cursor:pointer">${label}
    <input type="checkbox" data-setting="${key}" ${on ? 'checked' : ''} style="accent-color:#e8c27a"></label>`
}
