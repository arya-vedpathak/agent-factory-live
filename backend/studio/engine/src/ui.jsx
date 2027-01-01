import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { Icon } from './icons'
import { badgeColor } from './format'

// ---------- toasts + confirm dialog (one provider for the whole app) ----------
const Ctx = createContext(null)
export const useUI = () => useContext(Ctx)

export function UIProvider({ children }) {
  const [toasts, setToasts] = useState([])
  const [dialog, setDialog] = useState(null)
  const toast = useCallback((msg, kind = 'ok') => {
    const id = Math.random().toString(36).slice(2)
    setToasts((t) => [...t.slice(-3), { id, msg, kind }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === 'err' ? 6000 : 3200)
  }, [])
  const confirm = useCallback((opts) => new Promise((resolve) => setDialog({ ...opts, resolve })), [])
  const close = (v) => { dialog?.resolve(v); setDialog(null) }
  return <Ctx.Provider value={{ toast, confirm }}>
    {children}
    <div className="toasts" role="status" aria-live="polite">{toasts.map((t) => <div key={t.id} className={`toast toast-${t.kind}`}><Icon name={t.kind === 'err' ? 'alert' : t.kind === 'info' ? 'info' : 'checkCircle'} size={17} /><span>{t.msg}</span></div>)}</div>
    {dialog && <Modal onClose={() => close(false)} small>
      <div className="dialog"><div className={`dialog-icon ${dialog.danger ? 'danger' : ''}`}><Icon name={dialog.danger ? 'alert' : 'info'} size={20} /></div>
        <h3>{dialog.title}</h3>{dialog.body && <p className="muted">{dialog.body}</p>}
        <div className="dialog-foot"><button className="btn" onClick={() => close(false)}>Cancel</button><button autoFocus className={`btn ${dialog.danger ? 'danger-solid' : 'primary'}`} onClick={() => close(true)}>{dialog.ok || 'Confirm'}</button></div></div>
    </Modal>}
  </Ctx.Provider>
}

// ---------- overlays ----------
function useEsc(onClose) { useEffect(() => { const f = (e) => e.key === 'Escape' && onClose?.(); addEventListener('keydown', f); return () => removeEventListener('keydown', f) }, [onClose]) }

export function Modal({ children, onClose, small, wide }) {
  useEsc(onClose)
  return <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}><div className={`modal ${small ? 'modal-sm' : ''} ${wide ? 'modal-lg' : ''}`} role="dialog" aria-modal="true">{children}</div></div>
}
export function SlideOver({ children, onClose, width = 560 }) {
  useEsc(onClose)
  return <div className="overlay overlay-side" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}><aside className="slide" style={{ width: `min(${width}px, 100vw)` }} role="dialog" aria-modal="true">{children}</aside></div>
}

export function Menu({ trigger, children, align = 'right' }) {
  const [open, setOpen] = useState(false); const ref = useRef(null)
  useEffect(() => { if (!open) return; const f = (e) => !ref.current?.contains(e.target) && setOpen(false); addEventListener('mousedown', f); return () => removeEventListener('mousedown', f) }, [open])
  return <div className="menu-wrap" ref={ref}>{trigger(() => setOpen((o) => !o), open)}{open && <div className={`menu menu-${align}`} onClick={() => setOpen(false)}>{children}</div>}</div>
}

// ---------- small pieces ----------
export function Badge({ f, v }) {
  if (v == null || v === '') return <span className="muted">—</span>
  const c = badgeColor(v, f?.options || [v])
  return <span className="badge" style={{ '--b': c }}><i />{v}</span>
}
export function Avatar({ text, size = 32, i = 0 }) {
  const t = String(text || '?').trim(); const parts = t.split(/\s+/)
  const init = ((parts[0]?.[0] || '?') + (parts.length > 1 ? parts[parts.length - 1][0] : '')).toUpperCase()
  return <span className="avatar" style={{ width: size, height: size, fontSize: size * 0.38, '--a': `var(--c${(t.charCodeAt(0) + i) % 8})` }}>{init}</span>
}
export function Empty({ icon = 'layers', title, body, action }) {
  return <div className="empty-state"><div className="empty-art"><span /><span /><Icon name={icon} size={26} /></div><h3>{title}</h3>{body && <p className="muted">{body}</p>}{action}</div>
}
export const Skeleton = ({ rows = 5 }) => <div className="skeleton">{Array.from({ length: rows }, (_, i) => <div key={i} className="sk-row" style={{ animationDelay: `${i * 80}ms` }} />)}</div>
export function Switch({ checked, onChange, label }) {
  return <label className="switch"><input type="checkbox" checked={!!checked} onChange={(e) => onChange(e.target.checked)} /><span className="track"><span className="thumb" /></span>{label && <span>{label}</span>}</label>
}
export function Tabs({ tabs, value, onChange }) {
  return <div className="tabs" role="tablist">{tabs.map((t) => <button key={t.key} role="tab" aria-selected={value === t.key} className={value === t.key ? 'on' : ''} onClick={() => onChange(t.key)}>{t.icon && <Icon name={t.icon} size={15} />}{t.label}{t.count != null && <span className="count">{t.count}</span>}</button>)}</div>
}
export function Spinner({ size = 16 }) { return <span className="spinner" style={{ width: size, height: size }} /> }
