// Small helpers shared by every factory screen. The auth token is added by team.js (installAuth patches fetch).
import { tokenUrl } from '../team.js'
export const API = (import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : ''))
export async function req(path, { method = 'GET', body } = {}) {
  let res
  try { res = await fetch(`${API}${path}`, { method, headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined }) }
  catch { throw new Error('Cannot reach the factory backend. Start it with start-backend (port 8000).') }
  let data = null
  try { data = await res.json() } catch { /* empty */ }
  if (!res.ok) throw new Error((data && (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))) || `Request failed (${res.status})`)
  return data
}
export const download = (projectId) => window.open(tokenUrl(`${API}/api/download/${encodeURIComponent(projectId)}`), '_blank', 'noopener')
export const previewUrl = (historyId) => tokenUrl(`${API}/api/studio/projects/${encodeURIComponent(historyId)}/preview`)
export function ago(iso) {
  if (!iso) return '—'
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  if (s < 86400 * 7) return `${Math.floor(s / 86400)} d ago`
  return new Date(iso).toLocaleDateString(undefined, { day: '2-digit', month: 'short', year: 'numeric' })
}
export const fmtDate = (iso) => (iso ? new Date(iso).toLocaleString(undefined, { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—')
export function toCSV(headers, rows) {
  const q = (v) => { const s = v == null ? '' : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s }
  return [headers.map(q).join(','), ...rows.map((r) => r.map(q).join(','))].join('\r\n')
}
export function saveFile(name, text, type = 'text/csv;charset=utf-8') {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([type.startsWith('text/csv') ? '﻿' + text : text], { type })); a.download = name
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove() }, 400)
}
