// REST adapter used by generated projects (talks to the generated backend on the same origin).
const KEY = 'app_token'
const store = { get: () => { try { return localStorage.getItem(KEY) } catch { return null } }, set: (v) => { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY) } catch { /* ignore */ } } }
export function createRestAdapter(base = '') {
  let onAuthFail = () => {}
  async function call(method, path, body) {
    const t = store.get()
    const res = await fetch(base + path, { method, headers: { 'Content-Type': 'application/json', ...(t ? { Authorization: `Bearer ${t}` } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) })
    let data = null; try { data = await res.json() } catch { /* empty */ }
    if (res.status === 401 && !path.startsWith('/api/auth/login')) onAuthFail()
    if (!res.ok) { const e = new Error((data && data.detail) || `Request failed (${res.status})`); e.status = res.status; e.errors = data && data.errors; throw e }
    return data
  }
  const qs = (q) => { const p = new URLSearchParams(); Object.entries(q || {}).forEach(([k, v]) => v !== '' && v != null && p.set(k, v)); const s = p.toString(); return s ? `?${s}` : '' }
  return {
    mode: 'rest', meta: () => call('GET', '/api/meta'),
    list: (k, q) => call('GET', `/api/${k}${qs(q)}`), options: (k) => call('GET', `/api/${k}/options`), get: (k, id) => call('GET', `/api/${k}/${id}`),
    create: (k, b) => call('POST', `/api/${k}`, b), update: (k, id, b) => call('PUT', `/api/${k}/${id}`, b), remove: (k, id) => call('DELETE', `/api/${k}/${id}`),
    dashboard: () => call('GET', '/api/dashboard'),
    scrape: (b) => call('POST', '/api/scraper/run', b), scrapeJobs: () => call('GET', '/api/scraper/jobs'), scrapeJob: (id) => call('GET', `/api/scraper/jobs/${id}`), scrapeDelete: (id) => call('DELETE', `/api/scraper/jobs/${id}`),
    authConfig: () => call('GET', '/api/auth/config'),
    async login(email, password) { const r = await call('POST', '/api/auth/login', { email, password }); store.set(r.token); return r.user },
    logout() { store.set(null) }, hasToken: () => !!store.get(), me: () => call('GET', '/api/auth/me'),
    onAuthFail(fn) { onAuthFail = fn },
    subscribe(fn) {
      let es
      try { const t = store.get(); es = new EventSource(`${base}/api/events${t ? `?token=${encodeURIComponent(t)}` : ''}`); es.onmessage = (m) => { try { fn(JSON.parse(m.data).entity) } catch { /* ignore */ } } } catch { /* SSE unavailable */ }
      return () => es && es.close()
    },
  }
}
