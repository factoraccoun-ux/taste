/** Asset slots: load by name, fall back to a stand-in, reject bad files. */
export interface Slot {
  name: string
  kind: 'sound' | 'voice' | 'image' | 'character' | 'model' | 'service'
  path: string
  standIn: string
  format: string[]
  maxBytes: number
  maxSeconds?: number
  width?: number
  height?: number
  note?: string
  line?: string
}

export interface FileInfo {
  bytes: number
  ext: string
  width?: number
  height?: number
  seconds?: number
  magic?: string // detected container from the first bytes
}

const MAGIC_EXT: Record<string, string[]> = {
  ogg: ['ogg'], mp3: ['mp3'], wav: ['wav'], webp: ['webp'], png: ['png'], jpg: ['jpg', 'jpeg'], hdr: ['hdr'],
}

/** Pure validator shared by the browser loader and the Node check script. */
export function validate(slot: Slot, f: FileInfo): string[] {
  const errs: string[] = []
  if (!slot.format.includes(f.ext)) errs.push(`${slot.name}: .${f.ext} not allowed (${slot.format.join(', ')})`)
  if (f.magic && !(MAGIC_EXT[f.magic] ?? []).includes(f.ext)) errs.push(`${slot.name}: file is really ${f.magic}, named .${f.ext}`)
  if (slot.maxBytes && f.bytes > slot.maxBytes) errs.push(`${slot.name}: ${f.bytes} bytes > ${slot.maxBytes}`)
  if (f.bytes === 0) errs.push(`${slot.name}: empty file`)
  if (slot.width && f.width !== undefined && f.width !== slot.width) errs.push(`${slot.name}: width ${f.width} != ${slot.width}`)
  if (slot.height && f.height !== undefined && f.height !== slot.height) errs.push(`${slot.name}: height ${f.height} != ${slot.height}`)
  if (slot.maxSeconds && f.seconds !== undefined && f.seconds > slot.maxSeconds) errs.push(`${slot.name}: ${f.seconds.toFixed(1)} s > ${slot.maxSeconds} s`)
  return errs
}

export function sniff(bytes: Uint8Array): string | undefined {
  const s = (a: number, b: number) => String.fromCharCode(...bytes.slice(a, b))
  if (s(0, 4) === 'OggS') return 'ogg'
  if (s(0, 3) === 'ID3' || (bytes[0] === 0xff && (bytes[1] & 0xe0) === 0xe0)) return 'mp3'
  if (s(0, 4) === 'RIFF' && s(8, 12) === 'WAVE') return 'wav'
  if (s(0, 4) === 'RIFF' && s(8, 12) === 'WEBP') return 'webp'
  if (bytes[0] === 0x89 && s(1, 4) === 'PNG') return 'png'
  if (bytes[0] === 0xff && bytes[1] === 0xd8) return 'jpg'
  if (s(0, 2) === '#?') return 'hdr'
  return undefined
}

let slots: Slot[] | null = null

export async function loadManifest(): Promise<Slot[]> {
  if (slots) return slots
  try {
    const r = await fetch(`${import.meta.env.BASE_URL}assets/manifest.json`)
    slots = ((await r.json()) as { slots: Slot[] }).slots
  } catch {
    slots = []
  }
  return slots
}

/** Try to load a slot's real file; returns null (use the stand-in) when missing or rejected. */
export async function fetchSlot(slot: Slot): Promise<ArrayBuffer | null> {
  if (!slot.path) return null
  try {
    const r = await fetch(`${import.meta.env.BASE_URL}${slot.path}`)
    if (!r.ok) return null
    const buf = await r.arrayBuffer()
    const ext = slot.path.split('.').pop() ?? ''
    const errs = validate(slot, { bytes: buf.byteLength, ext, magic: sniff(new Uint8Array(buf.slice(0, 16))) })
    if (errs.length) {
      console.warn('[assets] rejected', errs)
      return null
    }
    return buf
  } catch {
    return null
  }
}
