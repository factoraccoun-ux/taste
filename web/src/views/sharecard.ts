/** Share card: drawn on a canvas on your device. Your words, three things that held you. */
import { src, type CatItem } from '../catalogue'

function loadImg(url: string): Promise<HTMLImageElement | null> {
  return new Promise((res) => {
    const im = new Image()
    im.onload = () => res(im)
    im.onerror = () => res(null)
    im.src = url
  })
}

function wrap(ctx: CanvasRenderingContext2D, text: string, maxW: number): string[] {
  const words = text.split(' ')
  const lines: string[] = []
  let cur = ''
  for (const w of words) {
    const t = cur ? `${cur} ${w}` : w
    if (ctx.measureText(t).width > maxW && cur) {
      lines.push(cur)
      cur = w
    } else cur = t
  }
  if (cur) lines.push(cur)
  return lines
}

export async function makeShareCard(sentences: string[], items: CatItem[]): Promise<string> {
  const W = 1080
  const H = 1350
  const c = document.createElement('canvas')
  c.width = W
  c.height = H
  const ctx = c.getContext('2d')!
  await Promise.all([document.fonts.load('64px "Instrument Serif"'), document.fonts.load('24px "IBM Plex Mono"')])
  ctx.fillStyle = '#0e0d0c'
  ctx.fillRect(0, 0, W, H)
  const M = 84
  ctx.fillStyle = 'rgba(237,231,221,0.56)'
  ctx.font = '500 22px "IBM Plex Mono"'
  ctx.fillText('MY TASTE', M, M + 10)
  ctx.textAlign = 'right'
  ctx.fillText('TASTE · PROTOTYPE', W - M, M + 10)
  ctx.textAlign = 'left'
  ctx.strokeStyle = 'rgba(237,231,221,0.18)'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.moveTo(M, M + 36)
  ctx.lineTo(W - M, M + 36)
  ctx.stroke()
  // sentences
  let y = M + 140
  const size = sentences.join(' ').length > 120 ? 58 : 68
  ctx.font = `${size}px "Instrument Serif"`
  ctx.fillStyle = '#ede7dd'
  for (const s of sentences) {
    for (const line of wrap(ctx, s, W - M * 2)) {
      ctx.fillText(line, M, y)
      y += size * 1.08
    }
    y += size * 0.35
    if (y > H - 520) break
  }
  // three things that held you
  const ims = await Promise.all(items.slice(0, 3).map((i) => loadImg(src(i.img.s))))
  const gap = 12
  const tw = (W - M * 2 - gap * 2) / 3
  const th = tw * 1.25
  const ty = H - M - th - 40
  ims.forEach((im, i) => {
    const x = M + i * (tw + gap)
    if (im) ctx.drawImage(im, x, ty, tw, th)
    ctx.fillStyle = 'rgba(237,231,221,0.56)'
    ctx.font = '500 17px "IBM Plex Mono"'
    ctx.fillText(items[i].name.toUpperCase(), x, ty + th + 30)
  })
  ctx.fillStyle = '#e8c27a'
  ctx.font = 'italic 30px "Instrument Serif"'
  ctx.fillText('Things that don’t exist yet.', M, ty - 28)
  return c.toDataURL('image/png')
}
