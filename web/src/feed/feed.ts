/**
 * The feed: one object per screen, vertical snap. It watches how you look, not what you tap:
 * lingering, returning, opening and skipping become signals for the taste model.
 * When you stop scrolling, the room leans in (the "stop" moment on the direction timeline).
 */
import { preload, src, type CatItem } from '../catalogue'
import { stoppedCount, SIMULATED_LABEL } from '../crowd'
import { Director, fill, type Moment } from '../direction/timeline'
import moments from '../direction/moments.json'
import { Relight } from '../gl/relight'
import { sound } from '../audio/sound'
import type { Presence } from '../presence/presence'
import * as store from '../store'
import { tuning } from '../dev/tuning-values'
import { Picker } from './picker'

interface Slide {
  item: CatItem | null // null = the end-of-session slide
  el: HTMLElement
  img?: HTMLImageElement
  activeSince: number
  dwell: number
  visits: number
  zoomed: boolean
  stopped: boolean
  reason: string
}

export interface FeedOptions {
  picker: Picker
  presence: Presence
  reducedMotion: () => boolean
  useGL: () => boolean
  open: (item: CatItem) => void
  end: () => void
  announce: (text: string) => void
}

const M = moments as unknown as Record<string, Moment>

export class Feed {
  readonly el: HTMLElement
  private slides: Slide[] = []
  private active: Slide | null = null
  private io: IntersectionObserver
  private relight = new Relight()
  readonly director = new Director()
  private idleTimer: ReturnType<typeof setTimeout> | null = null
  private sessionCount = 0
  private ended = false
  private line: HTMLElement
  private opts: FeedOptions
  private lightState = { shift: 0, warm: 0, lift: 0 }
  private turnState = { p: 0 }

  constructor(root: HTMLElement, opts: FeedOptions) {
    this.opts = opts
    this.el = document.createElement('div')
    this.el.className = 'feed'
    this.el.setAttribute('role', 'feed')
    this.el.setAttribute('aria-label', 'Imaginary things, one at a time')
    this.el.tabIndex = -1
    root.append(this.el)
    this.line = document.createElement('p')
    this.line.className = 'stopline'
    this.line.setAttribute('aria-live', 'polite')
    root.append(this.line)

    this.io = new IntersectionObserver((entries) => this.onIntersect(entries), { root: this.el, threshold: [0.6] })
    this.el.addEventListener('scroll', () => this.onScroll(), { passive: true })
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) this.flushDwell()
      else if (this.active) this.active.activeSince = performance.now()
    })
    this.wireDirector()
    store.update((s) => s.sessions.push({ start: Date.now(), items: 0 }))
    this.fill(5)
  }

  private wireDirector(): void {
    const d = this.director
    d.register('light', {
      get: () => ({ ...this.lightState }),
      set: (v) => {
        Object.assign(this.lightState, v)
        this.paint()
      },
    })
    d.register('turn', {
      get: () => ({ ...this.turnState }),
      set: (v) => {
        Object.assign(this.turnState, v)
        this.paint()
      },
    })
    d.register('line', {
      get: () => ({}),
      set: () => {},
      act: (cue, vars) => {
        if (cue.do === 'hide') return this.line.classList.remove('on')
        this.line.innerHTML = `${fill(String(cue.text), vars)}<span class="label">${SIMULATED_LABEL}</span>`
        this.line.classList.add('on')
        this.opts.announce(fill(String(cue.text), vars) + ' (simulated people)')
      },
    })
    d.register('sound', {
      get: () => ({}),
      set: () => {},
      act: (cue) => (cue.do === 'tension' ? sound.tension(Number(cue.value)) : sound.play(String(cue.name))),
    })
    d.register('presence', { get: () => ({}), set: () => {}, act: (cue) => this.opts.presence.set(cue.state as never) })
    d.register('voice', {
      get: () => ({}),
      set: () => {},
      act: (cue) => sound.say(String(cue.line), String(cue.caption), store.get().settings.captions),
    })
  }

  // ---- building slides ---------------------------------------------------------------

  private fill(n: number): void {
    for (let i = 0; i < n; i++) {
      if (this.ended) return
      const total = this.slides.filter((s) => s.item).length
      if (total > 0 && total % store.get().settings.sessionLength === 0 && !this.slides.some((s) => !s.item && s.reason === `end-${total}`)) {
        this.appendEnd(total)
        return
      }
      const pick = this.opts.picker.next()
      this.append(pick.item, pick.reason)
    }
  }

  private append(item: CatItem, reason: string): void {
    const el = document.createElement('article')
    el.className = 'slide'
    el.dataset.id = item.id
    el.dataset.reason = reason
    el.setAttribute('aria-label', `${item.name}. ${item.typeLabel} by ${item.studioName}, in ${item.label}.`)
    el.style.setProperty('--slide-top', item.edge?.top ?? '#000')
    el.style.setProperty('--slide-bottom', item.edge?.bottom ?? '#0e0d0c')
    el.style.setProperty('--stage-top', `${tuning.stageTop * 100}%`)
    el.style.setProperty('--img', `url("${src(item.img.s)}")`)
    const stage = document.createElement('button')
    stage.className = 'stage'
    stage.setAttribute('aria-label', `Open ${item.name}`)
    const img = document.createElement('img')
    img.alt = `${item.name}: ${item.describe} ${item.typeLabel.toLowerCase()} in ${item.label}, photographed on a coloured surface.`
    img.decoding = 'async'
    img.draggable = false
    img.addEventListener('load', () => img.classList.add('on'))
    img.src = src(item.img.s)
    stage.append(img)
    stage.addEventListener('click', () => this.openActive(item))
    const cap = document.createElement('div')
    cap.className = 'caption'
    const bred = reason === 'bred' ? '<span class="label" style="color:var(--brass)">Bred from what you stopped for</span>' : ''
    cap.innerHTML = `<h2 class="name">${esc(item.name)}</h2><div class="meta"><span class="label">${esc(item.studioName)}</span><span class="label">${esc(item.label)}</span>${bred}</div>`
    el.append(stage, cap)
    this.el.append(el)
    const slide: Slide = { item, el, img, activeSince: 0, dwell: 0, visits: 0, zoomed: false, stopped: false, reason }
    this.slides.push(slide)
    this.io.observe(el)
  }

  private appendEnd(total: number): void {
    const el = document.createElement('article')
    el.className = 'slide endslide'
    el.dataset.end = '1'
    el.style.background = 'var(--night)'
    el.innerHTML = `<div class="end" style="position:absolute;background:none">
      <p class="label">${total} things tonight</p>
      <h1 style="margin-top:14px">That's the room<br>for tonight.</h1>
      <p class="body" style="margin-top:18px">Nothing here is going anywhere. What you lingered on has been noted, and you can see exactly what that means.</p>
      <div class="row"><a class="action" href="#/you">See your taste</a><button class="action quiet" data-more>Keep looking</button></div>
    </div>`
    el.querySelector('[data-more]')!.addEventListener('click', () => {
      this.ended = false
      this.fill(5)
      const next = this.slides[this.slides.findIndex((s) => s.el === el) + 1]
      next?.el.scrollIntoView({ behavior: this.opts.reducedMotion() ? 'auto' : 'smooth' })
    })
    this.el.append(el)
    const slide: Slide = { item: null, el, activeSince: 0, dwell: 0, visits: 0, zoomed: false, stopped: false, reason: `end-${total}` }
    this.slides.push(slide)
    this.io.observe(el)
    this.ended = true
  }

  // ---- watching ------------------------------------------------------------------------

  private onIntersect(entries: IntersectionObserverEntry[]): void {
    for (const e of entries) {
      if (!e.isIntersecting) continue
      const s = this.slides.find((x) => x.el === e.target)
      if (s && s !== this.active) this.activate(s)
    }
  }

  private activate(s: Slide): void {
    const prev = this.active
    if (prev) this.leave(prev)
    this.active = s
    s.visits++
    s.activeSince = performance.now()
    if (s.item) {
      sound.play('tick')
      this.sessionCount++
      store.update((st) => {
        const cur = st.sessions[st.sessions.length - 1]
        if (cur) cur.items = this.sessionCount
      })
      this.upgrade(s)
    } else {
      this.opts.end()
      this.director.play(M.end)
    }
    // keep a buffer of slides ahead and warm their images
    const idx = this.slides.indexOf(s)
    if (this.slides.length - idx < 4) this.fill(4)
    for (const n of this.slides.slice(idx + 1, idx + 4)) if (n.item) void preload(n.item.img.s)
    const n1 = this.slides[idx + 1]
    if (n1?.item) void preload(n1.item.img.l)
    this.release(idx)
    this.scheduleStop()
  }

  /** Swap in the large image when a slide becomes active. */
  private upgrade(s: Slide): void {
    if (!s.item || !s.img) return
    const big = src(s.item.img.l)
    if (s.img.src.endsWith(s.item.img.l)) return
    void preload(s.item.img.l).then(() => {
      if (s.img && this.active === s) s.img.src = big
    })
  }

  /** Free memory far behind the reader. */
  private release(idx: number): void {
    for (const s of this.slides.slice(0, Math.max(0, idx - 6))) {
      if (s.img && s.img.getAttribute('src')) {
        s.img.removeAttribute('src')
        s.img.classList.remove('on')
        s.img.dataset.released = '1'
      }
    }
    for (const s of this.slides.slice(Math.max(0, idx - 6), idx + 4)) {
      if (s.img?.dataset.released && s.item) {
        delete s.img.dataset.released
        s.img.src = src(s.item.img.s)
      }
    }
  }

  private leave(s: Slide): void {
    if (this.idleTimer) clearTimeout(this.idleTimer)
    if (s.stopped) this.director.play(M.leave)
    s.stopped = false
    this.detachGL(s)
    if (!s.item) return
    s.dwell += performance.now() - s.activeSince
    const sig: store.SignalRec = {
      itemId: s.item.id,
      dwellMs: Math.round(s.dwell),
      t: Date.now(),
      ...(s.visits > 1 ? { returned: true } : {}),
      ...(s.zoomed ? { zoomed: true } : {}),
      ...(s.dwell < tuning.skipMs && !s.zoomed && s.visits === 1 ? { skipped: true } : {}),
    }
    this.record(s.item, sig)
  }

  record(item: CatItem, sig: store.SignalRec): void {
    store.update((st) => {
      st.signals.push(sig)
      if (!st.seen.includes(item.id)) st.seen.push(item.id)
    })
    this.opts.picker.observe(item, sig)
    this.onSignal?.(item, sig)
  }

  onSignal: ((item: CatItem, sig: store.SignalRec) => void) | null = null

  private flushDwell(): void {
    const s = this.active
    if (!s) return
    s.dwell += performance.now() - s.activeSince
    s.activeSince = performance.now()
  }

  private onScroll(): void {
    if (this.active?.stopped) {
      this.active.stopped = false
      this.director.play(M.leave)
      this.detachGL(this.active)
    }
    this.scheduleStop()
  }

  private scheduleStop(): void {
    if (this.idleTimer) clearTimeout(this.idleTimer)
    // the very first object waits for the welcome line to finish
    const first = this.sessionCount <= 1 && !store.get().signals.length
    this.idleTimer = setTimeout(() => this.stop(), first ? Math.max(tuning.stopAfterMs, 5200) : tuning.stopAfterMs)
  }

  /** The signature moment. */
  private stop(): void {
    const s = this.active
    if (!s?.item || s.stopped) return
    s.stopped = true
    const vars = { stopped: stoppedCount(s.item).toLocaleString('en-GB') }
    if (this.opts.reducedMotion()) {
      this.line.innerHTML = `${fill('{stopped} people stopped here too.', vars)}<span class="label">${SIMULATED_LABEL}</span>`
      this.line.classList.add('on')
      return
    }
    this.attachGL(s)
    this.director.timeScale = tuning.momentSpeed
    void this.director.play(M.stop, vars)
  }

  private glFor: Slide | null = null
  private attachGL(s: Slide): void {
    if (!this.opts.useGL() || !this.relight.ok || !s.item || !s.img) return
    const stage = s.img.parentElement!
    const turn = s.item.img.t && s.item.img.frames ? s.item.img.t : null
    const load = (url: string, frames: number) => {
      const im = new Image()
      im.crossOrigin = 'anonymous'
      im.onload = () => {
        if (this.active !== s || !s.stopped) return
        stage.append(this.relight.canvas)
        this.relight.load(im, frames, s.item!.box)
        this.glFor = s
        this.paint()
      }
      im.src = src(url)
    }
    load(turn ?? s.item.img.l, turn ? s.item.img.frames! : 1)
  }

  private detachGL(s: Slide): void {
    if (this.glFor === s) {
      this.relight.canvas.remove()
      this.glFor = null
    }
  }

  private paint(): void {
    if (this.glFor) this.relight.set({ ...this.lightState, p: this.turnState.p })
    else if (this.active?.img && !this.opts.useGL()) {
      const l = this.lightState
      this.active.img.style.filter = l.shift || l.lift ? `brightness(${1 + 0.06 * l.lift + 0.04 * l.shift}) sepia(${0.08 * l.warm})` : ''
    }
  }

  private openActive(item: CatItem): void {
    const s = this.slides.find((x) => x.item?.id === item.id)
    if (s) s.zoomed = true
    this.opts.open(item)
  }

  // ---- keyboard ---------------------------------------------------------------------------

  step(dir: 1 | -1): void {
    const idx = this.active ? this.slides.indexOf(this.active) : 0
    const t = this.slides[Math.max(0, Math.min(this.slides.length - 1, idx + dir))]
    t?.el.scrollIntoView({ behavior: this.opts.reducedMotion() ? 'auto' : 'smooth' })
  }

  openCurrent(): void {
    if (this.active?.item) this.openActive(this.active.item)
  }

  get current(): CatItem | null {
    return this.active?.item ?? null
  }

  get count(): number {
    return this.slides.filter((s) => s.item).length
  }

  replayStop(): void {
    if (this.active) {
      this.active.stopped = false
      this.stop()
    }
  }

  skipMoment(): void {
    this.director.skip()
  }

  pause(): void {
    if (this.idleTimer) clearTimeout(this.idleTimer)
    this.flushDwell()
  }

  resume(): void {
    if (this.active) this.active.activeSince = performance.now()
    this.scheduleStop()
  }
}

export function esc(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)
}
