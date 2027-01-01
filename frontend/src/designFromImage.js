// Reads a reference screenshot / mock-up IN THE BROWSER (so any format the browser can open works: PNG, JPG, WebP, GIF, BMP, SVG, AVIF)
// and measures what it can honestly measure: background, card colour, accent, palette, dark/light and whether the menu is on the left, on top or floating.
// Nothing is uploaded: only these few numbers are sent to the factory.

const hex = (r, g, b) => '#' + [r, g, b].map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('')
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])
const lum = (c) => (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255
function hsv([r, g, b]) {
  r /= 255; g /= 255; b /= 255
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn
  let h = 0
  if (d) h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4
  return { h: (h * 60 + 360) % 360, s: mx ? d / mx : 0, v: mx }
}

async function load(file) {
  if (typeof createImageBitmap === 'function') {
    try { return await createImageBitmap(file) } catch { /* fall through to <img> (needed for SVG in some browsers) */ }
  }
  const url = URL.createObjectURL(file)
  try {
    return await new Promise((resolve, reject) => { const img = new Image(); img.onload = () => resolve(img); img.onerror = () => reject(new Error('decode')); img.src = url })
  } finally { setTimeout(() => URL.revokeObjectURL(url), 5000) }
}

function histogram(px, W, x0, y0, x1, y1) {
  const bins = new Map(); let total = 0
  for (let y = Math.floor(y0); y < Math.floor(y1); y++) {
    for (let x = Math.floor(x0); x < Math.floor(x1); x++) {
      const i = (y * W + x) * 4
      if (px[i + 3] < 200) continue
      const key = ((px[i] >> 3) << 10) | ((px[i + 1] >> 3) << 5) | (px[i + 2] >> 3)
      const b = bins.get(key) || { n: 0, r: 0, g: 0, b: 0 }
      b.n++; b.r += px[i]; b.g += px[i + 1]; b.b += px[i + 2]
      bins.set(key, b); total++
    }
  }
  const list = [...bins.values()].map((b) => ({ n: b.n, share: total ? b.n / total : 0, rgb: [b.r / b.n, b.g / b.n, b.b / b.n] })).sort((a, b) => b.n - a.n)
  return { list, total }
}

// Merge histogram bins whose colours are visually the same (a dark page often spreads over several neighbouring bins).
function clusters(list, radius = 14) {
  const out = []
  for (const b of list) {
    const c = out.find((x) => dist(x.rgb, b.rgb) < radius)
    if (c) { const n = c.n + b.n; c.rgb = c.rgb.map((v, i) => (v * c.n + b.rgb[i] * b.n) / n); c.n = n; c.share += b.share }
    else out.push({ n: b.n, share: b.share, rgb: [...b.rgb] })
  }
  return out.sort((a, b) => b.n - a.n)
}
const chroma = (c) => Math.max(...c) - Math.min(...c)

export async function analyzeImage(file) {
  if (!file || !file.type.startsWith('image/')) throw new Error('Please choose an image file.')
  if (file.size > 12 * 1024 * 1024) throw new Error('That image is larger than 12 MB. Please use a smaller screenshot.')
  let bmp
  try { bmp = await load(file) } catch { throw new Error('This browser cannot open that image. Use PNG, JPG, WebP, GIF, BMP or SVG.') }
  const W = 320, H = Math.max(40, Math.min(640, Math.round((bmp.height / bmp.width) * W)))
  const canvas = document.createElement('canvas'); canvas.width = W; canvas.height = H
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, W, H)
  ctx.drawImage(bmp, 0, 0, W, H)
  const px = ctx.getImageData(0, 0, W, H).data

  // 1. page background vs card colour: the two biggest calm (low-chroma) colours of the content area.
  const main = clusters(histogram(px, W, W * 0.22, H * 0.1, W * 0.99, H * 0.99).list)
  const calm = main.filter((c) => chroma(c.rgb) < 48 && c.share > 0.04)
  const first = calm[0] || main[0] || { rgb: [246, 247, 251], share: 1 }
  const second = calm.slice(1).find((c) => dist(c.rgb, first.rgb) > 6 && c.share > 0.06)
  let bg = first.rgb, surface = null
  if (second) {
    // Cards are lighter than the page in nearly every dashboard (white cards on grey, raised dark cards on darker page).
    const [dark, light] = lum(first.rgb) <= lum(second.rgb) ? [first, second] : [second, first]
    if (Math.abs(lum(light.rgb) - lum(dark.rgb)) < 0.45) { bg = dark.rgb; surface = light.rgb }
  }
  const mode = lum(bg) < 0.32 ? 'dark' : 'light'

  // 2. menu position: a left strip or top bar whose colour differs from the page.
  const left = clusters(histogram(px, W, 0, H * 0.12, W * 0.12, H * 0.95).list)[0]
  const top = clusters(histogram(px, W, W * 0.25, 0, W, H * 0.07).list)[0]
  const sideDistinct = left && left.share > 0.45 && dist(left.rgb, bg) > 12
  const topDistinct = top && top.share > 0.45 && dist(top.rgb, bg) > 12 && !(sideDistinct && dist(top.rgb, left.rgb) < 10)
  let layout = 'sidebar'
  if (sideDistinct) {
    const gap = clusters(histogram(px, W, 0, H * 0.3, Math.max(2, W * 0.012), H * 0.7).list)[0]
    layout = gap && dist(gap.rgb, bg) < 14 && dist(gap.rgb, left.rgb) > 18 ? 'floating' : 'sidebar'
  } else if (topDistinct) layout = 'topnav'

  // 3. text colour: the most frequent colour with strong contrast against the page.
  const all = clusters(histogram(px, W, 0, 0, W, H).list, 18)
  const text = all.filter((c) => chroma(c.rgb) < 60 && c.share > 0.0015 && Math.abs(lum(c.rgb) - lum(bg)) > 0.5).sort((a, b) => Math.abs(lum(b.rgb) - lum(bg)) - Math.abs(lum(a.rgb) - lum(bg)))[0]

  // 4. accent + palette: frequent, clearly coloured pixels (buttons, active menu, charts, badges).
  const coloured = all
    .map((b) => ({ ...b, ...hsv(b.rgb) }))
    .filter((b) => b.s >= 0.38 && b.v >= 0.35 && chroma(b.rgb) > 55 && dist(b.rgb, bg) > 50)
    .map((b) => ({ ...b, score: b.n * (0.4 + b.s) * (0.6 + b.v) }))
    .sort((a, b) => b.score - a.score)
  const palette = []
  for (const c of coloured) {
    if (palette.every((p) => Math.min(Math.abs(p.h - c.h), 360 - Math.abs(p.h - c.h)) > 24)) palette.push(c)
    if (palette.length >= 4) break
  }
  const ref = {
    bg: hex(...bg),
    surface: surface ? hex(...surface) : null,
    text: text ? hex(...text.rgb) : null,
    accent: palette[0] ? hex(...palette[0].rgb) : null,
    palette: palette.map((p) => hex(...p.rgb)),
    layout,
    side_bg: sideDistinct ? hex(...left.rgb) : null,
    top_bg: topDistinct ? hex(...top.rgb) : null,
    mode,
  }
  Object.keys(ref).forEach((k) => ref[k] == null && delete ref[k])
  const thumb = (() => { const c = document.createElement('canvas'); c.width = 160; c.height = Math.round((bmp.height / bmp.width) * 160) || 100; c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height); return c.toDataURL('image/jpeg', 0.7) })()
  return { ref, thumb }
}
