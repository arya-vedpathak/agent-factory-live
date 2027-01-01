import { createContext, useContext, useEffect, useId, useRef, useState, useCallback } from 'react'
import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react'

// ---------- toasts ----------
const ToastCtx = createContext(() => {})
export const useToast = () => useContext(ToastCtx)
export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const toast = useCallback((msg, kind = 'ok') => {
    const id = Math.random().toString(36).slice(2)
    setItems((x) => [...x.slice(-3), { id, msg, kind }])
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), kind === 'err' ? 6500 : 3200)
  }, [])
  return <ToastCtx.Provider value={toast}>{children}<div className="fx-toasts" role="status" aria-live="polite">{items.map((t) => <div key={t.id} className={`fx-toast fx-toast--${t.kind}`}>{t.kind === 'err' ? <AlertTriangle size={16} /> : t.kind === 'info' ? <Info size={16} /> : <CheckCircle2 size={16} />}<span>{t.msg}</span></div>)}</div></ToastCtx.Provider>
}

// ---------- layout pieces ----------
export function Card({ title, sub, action, children, className = '', pad = true }) {
  return <section className={`fx-card ${pad ? '' : 'fx-card--flush'} ${className}`}>
    {(title || action) && <header className="fx-card-head"><div>{title && <h3>{title}</h3>}{sub && <p>{sub}</p>}</div>{action}</header>}
    {children}
  </section>
}
export function PageHead({ icon: I, title, sub, children }) {
  return <header className="fx-page-head"><div className="fx-page-title">{I && <span className="fx-page-icon"><I size={20} /></span>}<div><h1>{title}</h1>{sub && <p>{sub}</p>}</div></div><div className="fx-head-actions">{children}</div></header>
}
const PILL = { completed: 'ok', validated: 'ok', passed: 'ok', running: 'run', installing: 'run', starting: 'run', queued: 'q', idle: 'idle', stopped: 'idle', failed: 'bad', 'needs review': 'warn', finished: 'ok', verified: 'ok' }
export function Pill({ children, tone }) {
  const t = tone || PILL[String(children).toLowerCase()] || 'idle'
  return <span className={`fx-pill fx-pill--${t}`}>{children}</span>
}
export function Empty({ icon: I, title, body, action }) {
  return <div className="fx-empty">{I && <span className="fx-empty-icon"><I size={22} /></span>}<b>{title}</b>{body && <p>{body}</p>}{action}</div>
}
export function Modal({ title, onClose, children, wide, foot }) {
  useEffect(() => { const f = (e) => e.key === 'Escape' && onClose(); addEventListener('keydown', f); return () => removeEventListener('keydown', f) }, [onClose])
  return <div className="fx-overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose()}><div className={`fx-modal ${wide ? 'fx-modal--wide' : ''}`} role="dialog" aria-modal="true">
    <header className="fx-modal-head"><h3>{title}</h3><button className="fx-icon-btn" onClick={onClose} aria-label="Close"><X size={18} /></button></header>
    <div className="fx-modal-body">{children}</div>{foot && <footer className="fx-modal-foot">{foot}</footer>}</div></div>
}
export function Popover({ trigger, children, align = 'right', width = 320 }) {
  const [open, setOpen] = useState(false); const ref = useRef(null)
  useEffect(() => { if (!open) return; const f = (e) => !ref.current?.contains(e.target) && setOpen(false); addEventListener('mousedown', f); return () => removeEventListener('mousedown', f) }, [open])
  return <div className="fx-pop-wrap" ref={ref}>{trigger(() => setOpen((o) => !o), open)}{open && <div className={`fx-pop fx-pop--${align}`} style={{ width }} onClick={(e) => e.target.closest('[data-close]') && setOpen(false)}>{children}</div>}</div>
}
export function Avatar({ name, size = 32 }) {
  const t = String(name || '?').trim(); const p = t.split(/\s+/)
  const init = ((p[0]?.[0] || '?') + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase()
  const hue = [...t].reduce((h, c) => (h * 31 + c.charCodeAt(0)) % 360, 0)
  return <span className="fx-avatar" style={{ width: size, height: size, fontSize: size * 0.38, background: `linear-gradient(135deg, hsl(${hue} 70% 62%), hsl(${(hue + 40) % 360} 70% 48%))` }}>{init}</span>
}
export const Progress = ({ value, tone = 'brand' }) => <div className={`fx-progress fx-progress--${tone}`}><i style={{ width: `${Math.max(0, Math.min(100, value))}%` }} /></div>

// ---------- charts (SVG, theme-coloured) ----------
export function AreaChart({ labels, series, height = 210 }) {
  const id = useId().replace(/:/g, '')
  const W = 640, H = height, PL = 40, PR = 10, PT = 12, PB = 26
  const max = Math.max(1, ...series.flatMap((s) => s.values)) * 1.15
  const [hover, setHover] = useState(null)
  const x = (i) => PL + (labels.length < 2 ? (W - PL - PR) / 2 : (i / (labels.length - 1)) * (W - PL - PR))
  const y = (v) => PT + (1 - v / max) * (H - PT - PB)
  const path = (vals) => vals.map((v, i) => { const px = x(i), py = y(v); if (!i) return `M${px},${py}`; const qx = x(i - 1), qy = y(vals[i - 1]); const cx = (qx + px) / 2; return `C${cx},${qy} ${cx},${py} ${px},${py}` }).join(' ')
  const ticks = [0, 0.5, 1].map((t) => Math.round(max * t))
  return <svg viewBox={`0 0 ${W} ${H}`} className="fx-area" role="img" aria-label="Activity chart" onMouseLeave={() => setHover(null)}>
    <defs>{series.map((s, k) => <linearGradient key={k} id={`${id}g${k}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={s.color} stopOpacity=".45" /><stop offset="1" stopColor={s.color} stopOpacity="0" /></linearGradient>)}</defs>
    {ticks.map((t, i) => <g key={i}><line x1={PL} x2={W - PR} y1={y(t)} y2={y(t)} stroke="var(--fx-line)" strokeDasharray={i ? '3 5' : ''} /><text x={PL - 8} y={y(t) + 4} textAnchor="end" className="fx-axis">{t}</text></g>)}
    {series.map((s, k) => <g key={k}><path d={`${path(s.values)} L${x(labels.length - 1)},${H - PB} L${x(0)},${H - PB} Z`} fill={`url(#${id}g${k})`} /><path d={path(s.values)} fill="none" stroke={s.color} strokeWidth="2.4" strokeLinecap="round" /></g>)}
    {labels.map((l, i) => i % Math.max(1, Math.ceil(labels.length / 7)) === 0 && <text key={i} x={x(i)} y={H - 6} textAnchor="middle" className="fx-axis">{l}</text>)}
    {labels.map((_, i) => <rect key={i} x={x(i) - (W / labels.length) / 2} y="0" width={W / labels.length} height={H} fill="transparent" onMouseEnter={() => setHover(i)} />)}
    {hover != null && <g pointerEvents="none"><line x1={x(hover)} x2={x(hover)} y1={PT} y2={H - PB} stroke="var(--fx-muted)" strokeOpacity=".4" />
      {series.map((s, k) => <circle key={k} cx={x(hover)} cy={y(s.values[hover])} r="4.5" fill="var(--fx-card)" stroke={s.color} strokeWidth="2.5" />)}
      <g transform={`translate(${Math.min(W - 150, Math.max(PL, x(hover) + 10))},${PT + 4})`}><rect width="140" height={22 + series.length * 16} rx="8" fill="var(--fx-pop)" stroke="var(--fx-line)" /><text x="10" y="16" className="fx-tip-h">{labels[hover]}</text>{series.map((s, k) => <text key={k} x="10" y={34 + k * 16} className="fx-tip" fill={s.color}>{s.name}: {s.values[hover]}</text>)}</g></g>}
  </svg>
}
export function BarList({ items, color = 'var(--fx-brand)', empty = 'No data yet' }) {
  if (!items.length) return <p className="fx-muted fx-small">{empty}</p>
  const max = Math.max(1, ...items.map((i) => i[1]))
  return <div className="fx-bars">{items.map(([label, v], i) => <div className="fx-bar" key={label + i}><span className="fx-bar-l" title={label}>{label}</span><span className="fx-bar-t"><i style={{ width: `${Math.max(4, (v / max) * 100)}%`, background: Array.isArray(color) ? color[i % color.length] : color }} /></span><b>{v}</b></div>)}</div>
}
export function Donut({ items, colors }) {
  const total = items.reduce((s, i) => s + i[1], 0)
  if (!total) return <p className="fx-muted fx-small">No data yet</p>
  const R = 40, C = 2 * Math.PI * R; let off = 0
  return <div className="fx-donut"><svg viewBox="0 0 100 100" width="140" height="140"><circle cx="50" cy="50" r={R} fill="none" stroke="var(--fx-line)" strokeWidth="11" />
    {items.map(([l, v], i) => { const len = (v / total) * C; const el = <circle key={l} cx="50" cy="50" r={R} fill="none" stroke={colors[i % colors.length]} strokeWidth="11" strokeDasharray={`${Math.max(0, len - 1)} ${C - len + 1}`} strokeDashoffset={-off} transform="rotate(-90 50 50)"><title>{`${l}: ${v}`}</title></circle>; off += len; return el })}
    <text x="50" y="52" textAnchor="middle" className="fx-donut-v">{total}</text><text x="50" y="63" textAnchor="middle" className="fx-donut-l">total</text></svg>
    <ul>{items.map(([l, v], i) => <li key={l}><i style={{ background: colors[i % colors.length] }} /><span>{l}</span><b>{Math.round((v / total) * 100)}%</b></li>)}</ul></div>
}
export const PALETTE = ['#7356f9', '#22b8cf', '#34d399', '#f59e0b', '#f472b6', '#60a5fa', '#a78bfa', '#fb7185']
