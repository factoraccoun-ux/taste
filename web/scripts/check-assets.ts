/** Validate every filled asset slot on disk: `npm run check-assets`. Exit 1 on a bad file. */
import { readFileSync, existsSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { validate, sniff, type Slot } from '../src/assets/manifest'

const pub = join(import.meta.dirname, '..', 'public')
const { slots } = JSON.parse(readFileSync(join(pub, 'assets/manifest.json'), 'utf8')) as { slots: Slot[] }
let bad = 0
for (const s of slots) {
  if (!s.path) { console.log(`slot   ${s.name}: service slot, stand-in "${s.standIn}"`); continue }
  const p = join(pub, s.path)
  if (!existsSync(p)) { console.log(`empty  ${s.name}: using stand-in "${s.standIn}"`); continue }
  const bytes = readFileSync(p)
  const info: { bytes: number; ext: string; magic?: string; width?: number; height?: number } = {
    bytes: statSync(p).size, ext: p.split('.').pop()!, magic: sniff(new Uint8Array(bytes.subarray(0, 16))),
  }
  if (info.magic === 'png') { info.width = bytes.readUInt32BE(16); info.height = bytes.readUInt32BE(20) }
  if (info.magic === 'webp' && bytes.toString('ascii', 12, 16) === 'VP8X') {
    info.width = 1 + bytes.readUIntLE(24, 3); info.height = 1 + bytes.readUIntLE(27, 3)
  }
  const errs = validate(s, info)
  if (errs.length) { bad++; errs.forEach((e) => console.log(`REJECT ${e}`)) } else console.log(`ok     ${s.name}`)
}
process.exit(bad ? 1 : 0)
