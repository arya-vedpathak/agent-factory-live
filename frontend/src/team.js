// Team login helpers: remembers the session token and adds it to every call to the factory API.
// Installing this once means none of the existing screens had to change how they call fetch().
const BASE = (import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : ''))
const KEY = 'agent-factory-team-token'

export function getToken() {
  try { return localStorage.getItem(KEY) || '' } catch { return '' }
}
export function setToken(token) {
  try { token ? localStorage.setItem(KEY, token) : localStorage.removeItem(KEY) } catch { /* private mode */ }
}
// For iframes and file downloads, which cannot send an Authorization header.
export function tokenUrl(url) {
  const t = getToken()
  if (!t || typeof url !== 'string' || !url.startsWith(`${BASE}/api/`) || url.includes('token=')) return url
  return url + (url.includes('?') ? '&' : '?') + 'token=' + encodeURIComponent(t)
}

let installed = false
export function installAuth(onUnauthorized) {
  if (installed) return
  installed = true
  const realFetch = window.fetch.bind(window)
  const open = window.open.bind(window)
  window.fetch = async (input, init = {}) => {
    const url = typeof input === 'string' ? input : input?.url || ''
    const isApi = url.startsWith(`${BASE}/api/`)
    const isAuthCall = /\/api\/team\/(login|signup)/.test(url)
    if (isApi && !isAuthCall && getToken()) {
      const headers = new Headers(init.headers || {})
      headers.set('Authorization', `Bearer ${getToken()}`)
      init = { ...init, headers }
    }
    const res = await realFetch(input, init)
    if (isApi && !isAuthCall && res.status === 401) onUnauthorized?.()
    return res
  }
  window.open = (u, ...rest) => open(typeof u === 'string' ? tokenUrl(u) : u, ...rest)
}

export function timeAgo(iso) {
  if (!iso) return 'never'
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  return new Date(iso).toLocaleDateString()
}
