import './styles.css'
import { loadCatalogue, byId, type CatItem } from './catalogue'
import { Feed } from './feed/feed'
import { Picker } from './feed/picker'
import { Presence } from './presence/presence'
import { sound } from './audio/sound'
import { loadManifest, fetchSlot } from './assets/manifest'
import * as store from './store'
import { reducedMotion, useGL } from './quality'
import { renderItem } from './views/item'
import { renderProfile, snapshotHistory } from './views/profile'
import { renderDrop } from './views/drop'
import { Director, type Moment } from './direction/timeline'
import moments from './direction/moments.json'
import { startBreeding } from './feed/breeding'

const M = moments as unknown as Record<string, Moment>
const app = document.getElementById('app')!

function el(html: string): HTMLElement {
  const t = document.createElement('template')
  t.innerHTML = html.trim()
  return t.content.firstElementChild as HTMLElement
}

async function boot(): Promise<void> {
  const all = await loadCatalogue()
  const st = store.get()
  if (!localStorage.getItem('taste.seed')) localStorage.setItem('taste.seed', String(Math.floor(Math.random() * 1e9)))
  const seed = Number(localStorage.getItem('taste.seed'))
  const opening = (await fetch(`${import.meta.env.BASE_URL}opening.json`).then((r) => (r.ok ? r.json() : [])).catch(() => [])) as string[]
  const picker = new Picker(all.slice(), seed, st.signals.length ? [] : (opening.map(byId).filter(Boolean) as CatItem[]))
  // rebuild the model from what's stored on this device
  for (const s of st.signals) {
    const it = byId(s.itemId)
    if (it) picker.observe(it, s)
  }
  for (const c of st.corrections) picker.correct(c.c)
  picker.markSeen(st.seen.slice(-200))

  document.documentElement.classList.toggle('reduced', reducedMotion())
  const presence = new Presence()
  presence.voiceLevel = () => sound.voiceLevel

  // chrome: wordmark with its pilot light (the presence), and two quiet links
  const chrome = el(`<header class="chrome">
      <a class="wordmark" href="#/" aria-label="Taste, back to the room">Taste<span class="pilot" aria-hidden="true"></span></a>
      <nav aria-label="Main" style="display:flex;gap:18px"><a class="link" href="#/drop">Drop</a><a class="link" href="#/you">Your taste</a></nav>
    </header>`)
  const live = el(`<div class="sr" aria-live="polite" role="status"></div>`)
  const captions = el(`<div class="captions" aria-hidden="true"></div>`)
  const hint = el(`<p class="hint" aria-hidden="true"></p>`)
  app.append(chrome, live, captions, hint)
  const announce = (t: string) => (live.textContent = t)
  sound.onCaption = (t) => (captions.innerHTML = t && store.get().settings.captions ? `<span>${t}</span>` : '')

  const feed = new Feed(app, {
    picker,
    presence,
    reducedMotion,
    useGL,
    open: (item) => (location.hash = `#/item/${item.id}`),
    end: () => snapshotHistory(picker),
    announce,
  })
  feed.director.register('hint', {
    get: () => ({}),
    set: () => {},
    act: (cue) => {
      hint.textContent = String(cue.text ?? hint.textContent)
      hint.classList.toggle('on', cue.do === 'show')
    },
  })
  startBreeding(feed, picker)

  // presence loop: the pilot light breathes, blinks, leans and speaks
  const pilot = chrome.querySelector('.pilot') as HTMLElement
  let last = performance.now()
  const loop = (now: number) => {
    const o = presence.step(Math.min(0.1, (now - last) / 1000))
    last = now
    pilot.style.opacity = String(Math.max(0.15, Math.min(1, 0.55 + o.level * 0.8)))
    pilot.style.transform = `translate(${o.lookX * 2}px, ${o.lookY * 2}px) scale(${1 + o.attention * 0.25})`
    requestAnimationFrame(loop)
  }
  requestAnimationFrame(loop)

  // sound starts on the first deliberate tap, if allowed
  const firstTap = () => {
    if (store.get().settings.sound) sound.start()
    void loadSounds()
  }
  addEventListener('pointerdown', firstTap, { once: true })
  addEventListener('keydown', firstTap, { once: true })
  document.addEventListener('taste:settings', () => {
    const s = store.get().settings
    document.documentElement.classList.toggle('reduced', reducedMotion())
    if (s.sound) sound.start()
    else sound.stop()
  })

  // keyboard
  addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) return
    const onFeed = !location.hash || location.hash === '#/'
    if (e.key === 'Escape' && !onFeed) return void (location.hash = '#/')
    if (!onFeed) return
    if (e.key === 'ArrowDown' || e.key === 'j' || e.key === 'PageDown') (e.preventDefault(), feed.step(1))
    else if (e.key === 'ArrowUp' || e.key === 'k' || e.key === 'PageUp') (e.preventDefault(), feed.step(-1))
    else if (e.key === 'Enter' || e.key === 'o') feed.openCurrent()
    else if (e.key === 's') feed.skipMoment()
    else if (e.key === 'r') feed.replayStop()
    else if (e.key === 'm') {
      store.update((s) => (s.settings.sound = !s.settings.sound))
      document.dispatchEvent(new CustomEvent('taste:settings'))
    }
  })

  // routing
  const pageDirector = new Director()
  pageDirector.register('presence', { get: () => ({}), set: () => {}, act: (cue) => presence.set(cue.state as never) })
  pageDirector.register('sound', { get: () => ({}), set: () => {}, act: (cue) => (cue.do === 'tension' ? sound.tension(Number(cue.value)) : sound.play(String(cue.name))) })
  pageDirector.register('voice', { get: () => ({}), set: () => {}, act: (cue) => sound.say(String(cue.line), String(cue.caption), store.get().settings.captions) })
  pageDirector.register('light', { get: () => ({}), set: () => {} })
  pageDirector.register('line', { get: () => ({}), set: () => {}, act: () => {} })
  const back = () => (history.length > 1 ? history.back() : (location.hash = '#/'))
  const route = async () => {
    app.querySelectorAll('.page').forEach((p) => p.remove())
    captions.innerHTML = ''
    hint.classList.remove('on')
    const h = location.hash.replace(/^#/, '') || '/'
    const [, a, b] = h.split('/')
    if (!a) {
      feed.resume()
      feed.el.focus({ preventScroll: true })
      return
    }
    feed.pause()
    if (a === 'item' && b) await renderItem(app, decodeURIComponent(b), back)
    else if (a === 'you') {
      await renderProfile(app, picker, () => (location.hash = '#/'), route)
      void pageDirector.play(M.profile)
    } else if (a === 'drop') await renderDrop(app, () => (location.hash = '#/'), () => void pageDirector.play(M.drop))
    else location.hash = '#/'
    const page = app.querySelector('.page') as HTMLElement | null
    page?.setAttribute('tabindex', '-1')
    page?.focus({ preventScroll: true })
  }
  addEventListener('hashchange', () => void route())
  await route()
  if (!st.signals.length && !reducedMotion() && (!location.hash || location.hash === '#/')) void feed.director.play(M.first)

  if (new URLSearchParams(location.search).has('dev')) {
    const { mountPanel } = await import('./dev/panel')
    mountPanel({
      replay: () => feed.replayStop(),
      skip: () => feed.skipMoment(),
      info: () => `ranker: ${picker.name}\nitems: ${feed.count}\nsignals: ${store.get().signals.length}\nmoment: ${feed.director.playing ?? '-'}`,
    })
  }
  ;(window as unknown as Record<string, unknown>).__taste = { feed, picker, store, sound, presence }
}

async function loadSounds(): Promise<void> {
  const slots = await loadManifest()
  for (const s of slots.filter((x) => x.kind === 'sound' || x.kind === 'voice')) {
    const buf = await fetchSlot(s)
    if (!buf || !sound.ctx) continue
    try {
      const name = s.kind === 'voice' ? s.name : s.name.replace(/^sfx_/, '')
      sound.registerFile(name, await sound.ctx.decodeAudioData(buf))
    } catch {
      /* undecodable: keep the stand-in */
    }
  }
}

boot().catch((e) => {
  app.innerHTML = `<div class="page"><h1>The lights are off.</h1><p class="body">${String(e)}</p></div>`
})
