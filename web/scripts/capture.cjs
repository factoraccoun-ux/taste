/**
 * Quality loop capture: records each of the five key moments as a strip of frames.
 *   node web/scripts/capture.cjs <round> [baseUrl]
 * Writes preview/loop/round-<n>/<moment>.png (frames side by side) and per-frame PNGs.
 */
const { chromium, devices } = require('playwright')
const fs = require('fs')
const path = require('path')
const { execFileSync } = require('child_process')

const round = process.argv[2] || '0'
const base = process.argv[3] || 'http://127.0.0.1:5173/'
const out = path.join(__dirname, '..', '..', 'preview', 'loop', `round-${round}`)
fs.mkdirSync(out, { recursive: true })

async function strip(page, name, times, before) {
  const frames = []
  let t0 = 0
  if (before) await before()
  for (const t of times) {
    await page.waitForTimeout(Math.max(0, t - t0))
    t0 = t
    const f = path.join(out, `${name}_${String(t).padStart(5, '0')}.png`)
    await page.screenshot({ path: f })
    frames.push(f)
  }
  return frames
}

;(async () => {
  const b = await chromium.launch()
  const ctx = await b.newContext({ ...devices['iPhone 13'], deviceScaleFactor: 2 })
  const p = await ctx.newPage()
  const errors = []
  p.on('pageerror', (e) => errors.push(e.message))
  const shots = {}
  await p.goto(base)
  shots.arrival = await strip(p, '1_arrival', [300, 1200, 2600, 4800])
  // move on, then stop on the second object
  await p.mouse.wheel(0, 900)
  shots.stop = await strip(p, '2_stop', [400, 1300, 1900, 2500, 3400, 4600])
  // open it
  await p.click('.slide:nth-child(2) .stage').catch(() => p.keyboard.press('Enter'))
  shots.closer = await strip(p, '3_closer', [600, 1500])
  await p.mouse.wheel(0, 700)
  shots.closer.push(...(await strip(p, '3_closer_b', [900])))
  // scroll a few items with dwell so the profile has something to say
  await p.goto(base + '#/')
  for (let i = 0; i < 14; i++) {
    await p.mouse.wheel(0, 900)
    await p.waitForTimeout(i % 3 === 0 ? 3500 : 700)
  }
  await p.goto(base + '#/you')
  shots.recognition = await strip(p, '4_recognition', [500, 1600])
  await p.goto(base + '#/drop')
  shots.drop = await strip(p, '5_drop', [400, 1500, 3200])
  await b.close()
  // assemble strips at 1x
  for (const [k, fr] of Object.entries(shots)) {
    execFileSync(path.join(__dirname, '..', '..', '.blender', 'bin', 'python'), ['-c', `
import sys
from PIL import Image
fs=sys.argv[2:]; ims=[Image.open(f).convert('RGB') for f in fs]
w,h=ims[0].size; s=0.5
st=Image.new('RGB',(int(w*s)*len(ims)+8*(len(ims)-1),int(h*s)),(60,60,60))
for i,im in enumerate(ims): st.paste(im.resize((int(w*s),int(h*s))),(i*(int(w*s)+8),0))
st.save(sys.argv[1])`, path.join(out, `${k}.png`), ...fr])
  }
  fs.writeFileSync(path.join(out, 'errors.json'), JSON.stringify(errors, null, 1))
  console.log('captured', Object.keys(shots).join(', '), 'errors:', errors.length)
})()
