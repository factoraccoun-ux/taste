/**
 * One WebGL2 canvas that sits over the active object and plays the light shift and turn.
 * One draw call per frame, two textures at most (still or turn sprite). If WebGL2 is not
 * available (or quality is low) the caller falls back to CSS filters.
 */
export interface LightState {
  shift: number // 0..1 key light moves across the object
  warm: number // 0..1 warms by about 200 K
  lift: number // -1..1.5 overall light level
  p: number // turn progress 0..1 (uses sprite frames when present, else a slow push-in)
}

const VS = `#version 300 es
in vec2 a; out vec2 uv;
void main(){ uv = vec2(a.x*0.5+0.5, 0.5-a.y*0.5); gl_Position = vec4(a,0.,1.); }`

const FS = `#version 300 es
precision mediump float;
in vec2 uv; out vec4 o;
uniform sampler2D tex; uniform float frames; uniform float p; uniform float shift; uniform float warm; uniform float lift;
uniform vec4 box; // object bounds in uv: x0,y0,x1,y1
vec3 frameAt(float f, vec2 q){ return texture(tex, vec2((q.x + f) / frames, q.y)).rgb; }
void main(){
  vec2 q = uv;
  vec3 c;
  if (frames > 1.5) {
    float f = p * (frames - 1.0);
    float f0 = floor(f);
    c = mix(frameAt(f0, q), frameAt(min(frames - 1.0, f0 + 1.0), q), smoothstep(0.0, 1.0, f - f0));
  } else {
    // no turn frames: a slow push-in toward the object's centre, a few percent
    vec2 ctr = vec2((box.x + box.z) * 0.5, (box.y + box.w) * 0.5);
    q = ctr + (q - ctr) / (1.0 + 0.022 * p);
    c = texture(tex, q).rgb;
  }
  // soft key light that travels across the object
  vec2 ctr = vec2((box.x + box.z) * 0.5, (box.y + box.w) * 0.5);
  vec2 sz = vec2(box.z - box.x, box.w - box.y);
  vec2 lp = ctr + vec2((-0.28 + 0.5 * shift) * sz.x, -0.22 * sz.y);
  vec2 d = (q - lp) / max(sz * 0.75, vec2(0.05));
  float g = exp(-dot(d, d));
  float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
  // lift shadows and mids more than highlights so nothing clips (about +0.4 EV at most)
  float gain = 1.0 + (0.09 * g * (0.3 + shift)) * (1.0 - smoothstep(0.45, 0.9, lum)) + 0.03 * lift * (1.0 - lum);
  c *= gain;
  c = c / (1.0 + max(vec3(0.0), c - 0.92) * 2.0);
  c *= vec3(1.0 + 0.045 * warm, 1.0 + 0.012 * warm, 1.0 - 0.05 * warm);
  o = vec4(c, 1.0);
}`

export class Relight {
  readonly canvas: HTMLCanvasElement
  private gl: WebGL2RenderingContext | null
  private prog: WebGLProgram | null = null
  private tex: WebGLTexture | null = null
  private u: Record<string, WebGLUniformLocation | null> = {}
  private frames = 1
  private box = [0.25, 0.3, 0.75, 0.9]
  state: LightState = { shift: 0, warm: 0, lift: 0, p: 0 }
  drawCalls = 0

  constructor() {
    this.canvas = document.createElement('canvas')
    this.canvas.className = 'relight'
    this.canvas.setAttribute('aria-hidden', 'true')
    this.gl = this.canvas.getContext('webgl2', { alpha: false, antialias: false, premultipliedAlpha: false, preserveDrawingBuffer: false })
    if (this.gl) this.init(this.gl)
  }

  get ok(): boolean {
    return !!this.gl && !!this.prog
  }

  private init(gl: WebGL2RenderingContext): void {
    const sh = (type: number, src: string) => {
      const s = gl.createShader(type)!
      gl.shaderSource(s, src)
      gl.compileShader(s)
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) ?? 'shader')
      return s
    }
    try {
      const p = gl.createProgram()!
      gl.attachShader(p, sh(gl.VERTEX_SHADER, VS))
      gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FS))
      gl.linkProgram(p)
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error('link')
      this.prog = p
      const buf = gl.createBuffer()
      gl.bindBuffer(gl.ARRAY_BUFFER, buf)
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW)
      const loc = gl.getAttribLocation(p, 'a')
      gl.enableVertexAttribArray(loc)
      gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0)
      for (const n of ['tex', 'frames', 'p', 'shift', 'warm', 'lift', 'box']) this.u[n] = gl.getUniformLocation(p, n)
      this.tex = gl.createTexture()
    } catch {
      this.prog = null
    }
  }

  /** Load the still (frames = 1) or a horizontal sprite of turn frames. */
  load(img: HTMLImageElement, frames = 1, box?: number[]): void {
    const gl = this.gl
    if (!gl || !this.prog) return
    this.frames = frames
    if (box) this.box = box
    const w = Math.round(img.naturalWidth / frames)
    const h = img.naturalHeight
    const dpr = Math.min(2, globalThis.devicePixelRatio || 1)
    const cw = Math.min(w, Math.round((this.canvas.clientWidth || w / dpr) * dpr))
    this.canvas.width = cw || w
    this.canvas.height = Math.round(((cw || w) * h) / w)
    gl.bindTexture(gl.TEXTURE_2D, this.tex)
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
  }

  set(v: Partial<LightState>): void {
    Object.assign(this.state, v)
    this.draw()
  }

  draw(): void {
    const gl = this.gl
    if (!gl || !this.prog) return
    gl.viewport(0, 0, this.canvas.width, this.canvas.height)
    gl.useProgram(this.prog)
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, this.tex)
    gl.uniform1i(this.u.tex, 0)
    gl.uniform1f(this.u.frames, this.frames)
    gl.uniform1f(this.u.p, this.state.p)
    gl.uniform1f(this.u.shift, this.state.shift)
    gl.uniform1f(this.u.warm, this.state.warm)
    gl.uniform1f(this.u.lift, this.state.lift)
    gl.uniform4fv(this.u.box, this.box)
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4)
    this.drawCalls++
  }
}
