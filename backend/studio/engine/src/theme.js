// Applies the project's design (colours, mode, radius, fonts) to CSS variables. Every component reads only these variables,
// so buttons, inputs, tables, charts, badges and the login screen all follow the same theme.
export const store = {
  get(k, d = null) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v) } catch { return d } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)) } catch { /* sandboxed preview or private mode */ } },
}

const rgb = (h) => { const n = parseInt(String(h).slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255] }
const hex = (r, g, b) => '#' + [r, g, b].map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('')
export const mix = (a, b, t) => { const x = rgb(a), y = rgb(b); return hex(...x.map((v, i) => v + (y[i] - v) * t)) }
const lin = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }
export const luminance = (h) => { const [r, g, b] = rgb(h); return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b) }
export const onColor = (h) => (luminance(h) > 0.42 ? '#0f172a' : '#ffffff')
const isHex = (h) => /^#[0-9a-f]{6}$/i.test(String(h || ''))

// A neutral version of the other mode that keeps the brand, chart colours and shape of the design.
function altVars(mode, brand) {
  if (mode === 'dark') {
    const bg = mix('#0b0e16', brand, 0.04)
    return { '--bg': bg, '--card': mix(bg, '#ffffff', 0.05), '--text': '#e7e9f0', '--muted': '#9298ab', '--line': mix(bg, '#ffffff', 0.1), '--side-bg': mix(bg, '#000000', 0.25), '--side-text': '#e7e9f0', '--side-muted': '#8a90a3', '--side-active': 'rgba(255,255,255,.07)', '--side-accent': '#ffffff', '--bg-image': 'none' }
  }
  return { '--bg': '#f5f6fa', '--card': '#ffffff', '--text': '#111827', '--muted': '#667085', '--line': '#e6e8ef', '--side-bg': '#ffffff', '--side-text': '#1f2937', '--side-muted': '#7a8194', '--side-active': mix('#ffffff', brand, 0.1), '--side-accent': brand, '--bg-image': 'none' }
}

export function applyTheme(bp, modeChoice) {
  const s = document.documentElement.style
  const d = bp.design || { mode: 'light', vars: {} }
  const brand = isHex(bp.brand?.color) ? bp.brand.color : '#4f46e5'
  const designMode = d.mode === 'dark' ? 'dark' : 'light'
  const mode = modeChoice === 'dark' || modeChoice === 'light' ? modeChoice : designMode
  const vars = { ...(d.vars || {}) }
  if (mode !== designMode) Object.assign(vars, altVars(mode, brand))
  for (const [k, v] of Object.entries(vars)) s.setProperty(k, v)
  if (!vars['--side-bg']) for (const k of ['--side-bg', '--side-text', '--side-muted', '--side-active', '--side-accent']) s.removeProperty(k)
  const bg = isHex(vars['--bg']) ? vars['--bg'] : mode === 'dark' ? '#0b0e16' : '#f5f6fa'
  const card = isHex(vars['--card']) ? vars['--card'] : mode === 'dark' ? mix(bg, '#ffffff', 0.05) : '#ffffff'
  const [r, g, b] = rgb(brand)
  const second = isHex(vars['--c1']) ? vars['--c1'] : mix(brand, '#0ea5e9', 0.6)
  s.setProperty('--brand', brand)
  s.setProperty('--brand-2', second)
  s.setProperty('--brand-soft', `rgba(${r},${g},${b},${mode === 'dark' ? 0.18 : 0.1})`)
  s.setProperty('--brand-ring', `rgba(${r},${g},${b},.35)`)
  s.setProperty('--on-brand', onColor(brand))
  s.setProperty('--hover', mode === 'dark' ? 'rgba(255,255,255,.045)' : 'rgba(15,23,42,.035)')
  s.setProperty('--card-2', mode === 'dark' ? mix(card, '#ffffff', 0.04) : mix(card, bg, 0.6))
  s.setProperty('--input', mode === 'dark' ? mix(bg, '#ffffff', 0.035) : '#ffffff')
  s.setProperty('--shadow', mode === 'dark' ? '0 1px 0 rgba(255,255,255,.03) inset, 0 10px 30px -12px rgba(0,0,0,.6)' : '0 1px 2px rgba(16,24,40,.05), 0 8px 24px -12px rgba(16,24,40,.12)')
  if (d.fonts) { s.setProperty('--font', d.fonts.body); s.setProperty('--font-head', d.fonts.head || d.fonts.body) }
  document.documentElement.dataset.mode = mode
  const meta = document.querySelector('meta[name="theme-color"]'); if (meta) meta.setAttribute('content', bg)
  return mode
}
