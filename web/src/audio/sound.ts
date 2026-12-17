/**
 * Sound system. Synthesized stand-ins for every sound (WebAudio, no files needed), separate
 * buses for music, effects and voice, music that shifts with tension, and ducking under speech.
 *
 * Files listed in the asset manifest (kind "sound" / "voice") replace the stand-ins when present.
 * Silent until the first deliberate tap (browsers require it, and the art bible wants it).
 */
export type Bus = 'music' | 'fx' | 'voice'

export interface Mix {
  master: number
  music: number
  fx: number
  voice: number
}

const PENTA = [0, 2, 4, 7, 9] // pentatonic degrees

export class Sound {
  ctx: AudioContext | null = null
  private buses: Partial<Record<Bus | 'master', GainNode>> = {}
  private duck: GainNode | null = null
  private music: { filter: BiquadFilterNode; pulse: GainNode; voices: OscillatorNode[] } | null = null
  private tensionValue = 0
  private files = new Map<string, AudioBuffer>()
  mix: Mix = { master: 0.8, music: 0.55, fx: 0.7, voice: 0.9 }
  enabled = false
  onCaption: ((text: string | null) => void) | null = null
  voiceLevel = 0 // 0..1 envelope of current speech, for the presence's "mouth"
  private analyser: AnalyserNode | null = null

  /** Call from a user gesture. */
  start(): void {
    if (this.ctx) {
      void this.ctx.resume()
      this.enabled = true
      return
    }
    const AC = (globalThis as unknown as { AudioContext?: typeof AudioContext }).AudioContext
    if (!AC) return
    const ctx = new AC()
    this.ctx = ctx
    const master = ctx.createGain()
    master.gain.value = this.mix.master
    master.connect(ctx.destination)
    this.buses.master = master
    const duck = ctx.createGain()
    duck.connect(master)
    this.duck = duck
    for (const b of ['music', 'fx', 'voice'] as Bus[]) {
      const g = ctx.createGain()
      g.gain.value = this.mix[b]
      g.connect(b === 'music' ? duck : master)
      this.buses[b] = g
    }
    this.analyser = ctx.createAnalyser()
    this.analyser.fftSize = 256
    this.buses.voice!.connect(this.analyser)
    this.roomTone()
    this.startMusic()
    this.enabled = true
    this.watchVoice()
  }

  stop(): void {
    this.enabled = false
    void this.ctx?.suspend()
  }

  setMix(m: Partial<Mix>): void {
    Object.assign(this.mix, m)
    if (!this.ctx) return
    const t = this.ctx.currentTime
    this.buses.master?.gain.setTargetAtTime(this.mix.master, t, 0.05)
    for (const b of ['music', 'fx', 'voice'] as Bus[]) this.buses[b]?.gain.setTargetAtTime(this.mix[b], t, 0.05)
  }

  registerFile(name: string, buf: AudioBuffer): void {
    this.files.set(name, buf)
  }

  /** 0 = calm, 1 = drop countdown. Opens the filter and brings in a soft pulse. */
  tension(v: number): void {
    this.tensionValue = Math.max(0, Math.min(1, v))
    if (!this.ctx || !this.music) return
    const t = this.ctx.currentTime
    this.music.filter.frequency.setTargetAtTime(380 + 2600 * this.tensionValue, t, 0.8)
    this.music.pulse.gain.setTargetAtTime(0.0 + 0.16 * this.tensionValue, t, 0.6)
  }

  play(name: string): void {
    if (!this.ctx || !this.enabled) return
    const file = this.files.get(name)
    if (file) return this.playBuffer(file, 'fx')
    const fn = (this as unknown as Record<string, () => void>)[`fx_${name}`]
    fn?.call(this)
  }

  /** Voice line: plays the file if one is in the manifest, otherwise captions only. Music ducks -9 dB. */
  say(line: string, caption: string, captions = true): void {
    const file = this.files.get(`voice_${line}`)
    if (captions && caption) this.onCaption?.(caption)
    const dur = file ? file.duration : Math.min(4.5, 1.2 + caption.length * 0.055)
    if (this.ctx && this.enabled && this.duck) {
      const t = this.ctx.currentTime
      this.duck.gain.setTargetAtTime(0.355, t, 0.08) // -9 dB
      this.duck.gain.setTargetAtTime(1, t + dur, 0.4)
      if (file) this.playBuffer(file, 'voice')
    }
    setTimeout(() => this.onCaption?.(null), dur * 1000 + 600)
  }

  // ---- stand-ins ------------------------------------------------------------------------

  private roomTone(): void {
    const ctx = this.ctx!
    const len = ctx.sampleRate * 4
    const buf = ctx.createBuffer(1, len, ctx.sampleRate)
    const d = buf.getChannelData(0)
    let b = 0
    for (let i = 0; i < len; i++) {
      b = 0.985 * b + 0.015 * (Math.random() * 2 - 1) // brown-ish noise
      d[i] = b * 3
    }
    const src = ctx.createBufferSource()
    src.buffer = buf
    src.loop = true
    const lp = ctx.createBiquadFilter()
    lp.type = 'lowpass'
    lp.frequency.value = 220
    const g = ctx.createGain()
    g.gain.value = 0.012 // about -38 dBFS
    src.connect(lp).connect(g).connect(this.buses.music!)
    src.start()
  }

  private startMusic(): void {
    const ctx = this.ctx!
    const filter = ctx.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = 380
    filter.Q.value = 0.6
    const pad = ctx.createGain()
    pad.gain.value = 0.05
    filter.connect(pad).connect(this.buses.music!)
    const root = 110 // A2
    const voices: OscillatorNode[] = []
    ;[0, 7, 12, 16].forEach((semi, i) => {
      const o = ctx.createOscillator()
      o.type = i % 2 ? 'triangle' : 'sine'
      o.frequency.value = root * Math.pow(2, semi / 12)
      o.detune.value = (i - 1.5) * 4
      const lfo = ctx.createOscillator()
      lfo.frequency.value = 0.03 + i * 0.011
      const lg = ctx.createGain()
      lg.gain.value = 3
      lfo.connect(lg).connect(o.detune)
      lfo.start()
      o.connect(filter)
      o.start()
      voices.push(o)
    })
    // slow pentatonic drift: every ~9 s one voice moves to a neighbouring degree
    let step = 0
    setInterval(() => {
      if (!this.ctx) return
      step++
      const v = voices[step % voices.length]
      const deg = PENTA[(step * 3) % PENTA.length] + (step % 2 ? 12 : 0)
      v.frequency.setTargetAtTime(root * Math.pow(2, deg / 12) * (step % voices.length === 0 ? 0.5 : 1), this.ctx.currentTime, 2.5)
    }, 9000)
    // pulse for tension
    const pulse = ctx.createGain()
    pulse.gain.value = 0
    const po = ctx.createOscillator()
    po.frequency.value = root * 2
    const am = ctx.createGain()
    am.gain.value = 0
    const lfo = ctx.createOscillator()
    lfo.frequency.value = 1.6
    const lfg = ctx.createGain()
    lfg.gain.value = 0.5
    lfo.connect(lfg).connect(am.gain)
    po.connect(am).connect(pulse).connect(filter)
    po.start()
    lfo.start()
    this.music = { filter, pulse, voices }
    this.tension(this.tensionValue)
  }

  private env(o: AudioNode, bus: Bus, a: number, d: number, peak: number): GainNode {
    const ctx = this.ctx!
    const g = ctx.createGain()
    const t = ctx.currentTime
    g.gain.setValueAtTime(0.0001, t)
    g.gain.exponentialRampToValueAtTime(peak, t + a)
    g.gain.exponentialRampToValueAtTime(0.0001, t + a + d)
    o.connect(g).connect(this.buses[bus]!)
    return g
  }

  /** Soft felt tick on snap. */
  fx_tick(): void {
    const ctx = this.ctx!
    const n = ctx.createBufferSource()
    const buf = ctx.createBuffer(1, ctx.sampleRate * 0.05, ctx.sampleRate)
    const d = buf.getChannelData(0)
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / d.length, 6)
    n.buffer = buf
    const bp = ctx.createBiquadFilter()
    bp.type = 'bandpass'
    bp.frequency.value = 1800
    bp.Q.value = 1.2
    n.connect(bp)
    this.env(bp, 'fx', 0.002, 0.06, 0.25)
    n.start()
  }

  /** Low wooden knock when an item crosses the line. */
  fx_knock(): void {
    const ctx = this.ctx!
    const o = ctx.createOscillator()
    o.type = 'sine'
    const t = ctx.currentTime
    o.frequency.setValueAtTime(190, t)
    o.frequency.exponentialRampToValueAtTime(95, t + 0.18)
    this.env(o, 'fx', 0.004, 0.35, 0.5)
    o.start()
    o.stop(t + 0.5)
  }

  /** Warm swell for the signature moment. */
  fx_swell(): void {
    const ctx = this.ctx!
    const t = ctx.currentTime
    ;[220, 277.18, 329.63].forEach((f, i) => {
      const o = ctx.createOscillator()
      o.type = 'sine'
      o.frequency.value = f
      const g = ctx.createGain()
      g.gain.setValueAtTime(0.0001, t)
      g.gain.exponentialRampToValueAtTime(0.05 - i * 0.012, t + 0.9)
      g.gain.exponentialRampToValueAtTime(0.0001, t + 2.6)
      o.connect(g).connect(this.buses.fx!)
      o.start(t)
      o.stop(t + 2.7)
    })
  }

  private playBuffer(buf: AudioBuffer, bus: Bus): void {
    const s = this.ctx!.createBufferSource()
    s.buffer = buf
    s.connect(this.buses[bus]!)
    s.start()
  }

  private watchVoice(): void {
    const a = this.analyser
    if (!a) return
    const data = new Uint8Array(a.fftSize)
    const loop = () => {
      a.getByteTimeDomainData(data)
      let sum = 0
      for (const v of data) sum += ((v - 128) / 128) ** 2
      const rms = Math.sqrt(sum / data.length)
      this.voiceLevel = this.voiceLevel * 0.7 + Math.min(1, rms * 6) * 0.3
      requestAnimationFrame(loop)
    }
    loop()
  }
}

export const sound = new Sound()
