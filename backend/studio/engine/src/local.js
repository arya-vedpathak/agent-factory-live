// In-browser adapter used by the live preview: same behaviour as the generated backends (validation, computed values, roll-ups).
const NUM = new Set(['int', 'float', 'percent', 'money'])
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

function evaluate(expr, vars) {
  const re = /\s*(\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*|[-+*/()])/y
  const toks = []; let m
  while (re.lastIndex < expr.length && (m = re.exec(expr))) toks.push(m[1])
  let i = 0
  const peek = () => toks[i]; const next = () => toks[i++]
  const factor = () => { const t = next(); if (t === '(') { const v = sum(); next(); return v } if (t == null) return 0; if (/^\d/.test(t)) return parseFloat(t); const v = Number(vars[t]); return Number.isFinite(v) ? v : 0 }
  const term = () => { let v = factor(); while (peek() === '*' || peek() === '/') { const op = next(); const r = factor(); v = op === '*' ? v * r : (r === 0 ? 0 : v / r) } return v }
  const sum = () => { let v = term(); while (peek() === '+' || peek() === '-') { const op = next(); const r = term(); v = op === '+' ? v + r : v - r } return v }
  return sum()
}
const roundFor = (t, v) => (!Number.isFinite(v) ? 0 : t === 'int' ? Math.round(v) : t === 'float' ? Math.round(v * 1e4) / 1e4 : Math.round(v * 100) / 100)
const today = () => new Date().toISOString().slice(0, 10)

export function createLocalAdapter(bp, seed) {
  const ENT = Object.fromEntries(bp.entities.map((e) => [e.key, { ...e, fmap: Object.fromEntries(e.fields.map((f) => [f.name, f])) }]))
  const PAR = {}
  for (const p of bp.entities) for (const f of p.fields) if (f.rollup) (PAR[f.rollup.entity] ||= []).push({ parent: p.key, field: f.name })
  const T = {}; const next = {}
  const listeners = new Set()
  const scrapeJobs = []
  for (const k of Object.keys(ENT)) {
    T[k] = ((seed && seed[k]) || []).map((r) => ({ ...r, created_at: new Date().toISOString(), updated_at: new Date().toISOString() }))
    next[k] = T[k].reduce((m, r) => Math.max(m, r.id), 0) + 1
  }
  const emit = (k) => listeners.forEach((fn) => fn(k))
  const announce = (k) => { emit(k); (PAR[k] || []).forEach((p) => emit(p.parent)) }
  const find = (k, id) => T[k].find((r) => r.id === id)

  function recompute(k, id, propagate = true, extra = []) {
    const e = ENT[k]; const row = find(k, id); if (!row) return
    for (const name of e.computed_order || []) {
      const f = e.fmap[name]
      if (f.rollup) {
        const r = f.rollup; const kids = T[r.entity].filter((c) => c[r.fk] === id)
        const vals = r.agg === 'count' ? kids.map(() => 1) : kids.map((c) => Number(c[r.field]) || 0)
        const agg = { count: (a) => a.length, sum: (a) => a.reduce((x, y) => x + y, 0), avg: (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0), min: (a) => (a.length ? Math.min(...a) : 0), max: (a) => (a.length ? Math.max(...a) : 0) }[r.agg]
        row[name] = roundFor(f.type, agg(vals))
      } else if (f.formula) row[name] = roundFor(f.type, evaluate(f.formula, row))
    }
    if (propagate) up(k, row, extra)
  }
  function up(k, row, extra = []) {
    for (const { parent, field } of PAR[k] || []) {
      const fk = ENT[parent].fmap[field].rollup.fk
      const ids = new Set([row ? row[fk] : null])
      for (const [pk, pid] of extra) if (pk === `${parent}.${fk}`) ids.add(pid)
      for (const pid of ids) if (pid != null) recompute(parent, pid, true)
    }
  }
  for (let pass = 0; pass < 3; pass++) for (const k of Object.keys(ENT)) T[k].forEach((r) => recompute(k, r.id, false))

  const titleOf = (e, r) => (r[e.title_field] != null && r[e.title_field] !== '' ? String(r[e.title_field]) : `${e.singular} #${r.id}`)
  function out(e, r) {
    const o = { id: r.id, created_at: r.created_at, updated_at: r.updated_at, _labels: {} }
    for (const f of e.fields) {
      o[f.name] = r[f.name] === undefined ? null : r[f.name]
      if (f.type === 'ref' && o[f.name] != null) { const t = find(f.ref, o[f.name]); o._labels[f.name] = t ? titleOf(ENT[f.ref], t) : `#${o[f.name]}` }
    }
    return o
  }
  function prepare(e, body, partial) {
    const data = {}, errors = {}
    for (const f of e.fields) {
      if (f.computed) continue
      if (partial && !(f.name in body)) continue
      let v = body[f.name]; if (v === '' || v === undefined) v = null
      if (v === null && !partial && f.default != null) v = f.default === 'today' ? (f.type === 'datetime' ? new Date().toISOString().slice(0, 16) : today()) : f.default
      if (v === null) { if (f.required && f.type !== 'bool') errors[f.name] = 'This field is required'; data[f.name] = f.type === 'bool' ? false : null; continue }
      if (NUM.has(f.type) || f.type === 'ref') { v = Number(v); if (!Number.isFinite(v)) { errors[f.name] = `${f.label} must be a number`; continue } if (f.type === 'int' || f.type === 'ref') v = Math.trunc(v); if (f.type === 'money') v = Math.round(v * 100) / 100 }
      else if (f.type === 'bool') v = v === true || v === 'true' || v === 1
      else { v = String(v); if (f.type === 'enum' && !f.options.includes(v)) { errors[f.name] = `${f.label} must be one of: ${f.options.join(', ')}`; continue } if (f.type === 'email' && !EMAIL.test(v)) { errors[f.name] = 'Enter a valid email address'; continue } }
      data[f.name] = v
    }
    for (const f of e.fields) {
      const v = data[f.name]; if (v == null || f.computed) continue
      if (f.type === 'ref' && !find(f.ref, v)) errors[f.name] = `${f.label} does not exist`
    }
    return { data, errors }
  }
  const uniq = (e, data, selfId, errors) => { for (const f of e.fields) if (f.unique && data[f.name] != null && T[e.key].some((r) => r.id !== selfId && r[f.name] === data[f.name])) errors[f.name] = `${f.label} must be unique` }
  const fail = (errors) => { const x = new Error('Please fix the highlighted fields'); x.errors = errors; x.status = 422; throw x }

  return {
    mode: 'local', meta: async () => bp,
    async list(k, q = {}) {
      const e = ENT[k]; let rows = T[k].slice()
      const text = String(q.q || '').trim().toLowerCase()
      const cols = e.fields.filter((f) => f.searchable).map((f) => f.name)
      if (text && cols.length) rows = rows.filter((r) => cols.some((c) => String(r[c] ?? '').toLowerCase().includes(text)))
      for (const [name, raw] of Object.entries(q)) {
        const f = e.fmap[name]; if (['q', 'sort', 'page', 'page_size'].includes(name) || !f || raw === '' || raw == null) continue
        rows = rows.filter((r) => (f.type === 'bool' ? (['1', 'true', 'yes', true].includes(raw) ? !!r[name] : !r[name]) : String(r[name]) === String(raw)))
      }
      const sort = String(q.sort || e.sort || '-id'); const col = sort.replace(/^-/, ''); const dir = sort.startsWith('-') ? -1 : 1
      rows.sort((a, b) => { const x = a[col], y = b[col]; const c = x == null ? -1 : y == null ? 1 : x < y ? -1 : x > y ? 1 : 0; return c * dir || b.id - a.id })
      const page = Math.max(1, parseInt(q.page, 10) || 1); const size = Math.max(1, Math.min(parseInt(q.page_size, 10) || 25, 1000))
      return { items: rows.slice((page - 1) * size, page * size).map((r) => out(e, r)), total: rows.length, page, page_size: size }
    },
    async options(k) { const e = ENT[k]; return T[k].map((r) => ({ id: r.id, label: titleOf(e, r) })).sort((a, b) => a.label.localeCompare(b.label)) },
    async get(k, id) { const r = find(k, id); if (!r) throw new Error(`${ENT[k].singular} not found`); return out(ENT[k], r) },
    async create(k, body) {
      const e = ENT[k]; const { data, errors } = prepare(e, body || {}, false); uniq(e, data, null, errors); if (Object.keys(errors).length) fail(errors)
      const row = { id: next[k]++, ...data, created_at: new Date().toISOString(), updated_at: new Date().toISOString() }
      T[k].push(row); recompute(k, row.id); announce(k); return out(e, row)
    },
    async update(k, id, body) {
      const e = ENT[k]; const row = find(k, id); if (!row) throw new Error(`${e.singular} not found`)
      const { data, errors } = prepare(e, body || {}, true); uniq(e, data, id, errors); if (Object.keys(errors).length) fail(errors)
      const extra = []; for (const { parent, field } of PAR[k] || []) { const fk = ENT[parent].fmap[field].rollup.fk; if (fk in data) extra.push([`${parent}.${fk}`, row[fk]]) }
      Object.assign(row, data, { updated_at: new Date().toISOString() }); recompute(k, id, true, extra); announce(k); return out(e, row)
    },
    async remove(k, id) {
      const e = ENT[k]; const row = find(k, id); if (!row) throw new Error(`${e.singular} not found`)
      for (const [ck, ce] of Object.entries(ENT)) for (const f of ce.fields) if (f.type === 'ref' && f.ref === k && !f.cascade && T[ck].some((r) => r[f.name] === id)) { const x = new Error(`Cannot delete this ${e.singular.toLowerCase()}: other records still depend on it.`); x.status = 409; throw x }
      const cascade = (key, rid) => { for (const [ck, ce] of Object.entries(ENT)) for (const f of ce.fields) if (f.type === 'ref' && f.ref === key && f.cascade) T[ck].filter((r) => r[f.name] === rid).forEach((r) => cascade(ck, r.id)); T[key] = T[key].filter((r) => r.id !== rid) }
      cascade(k, id)
      for (const { parent, field } of PAR[k] || []) { const fk = ENT[parent].fmap[field].rollup.fk; if (row[fk] != null) recompute(parent, row[fk], true) }
      for (const key of Object.keys(ENT)) for (const r of T[key]) recompute(key, r.id, false)
      announce(k); return { deleted: true }
    },
    async dashboard() {
      const match = (r, flt) => Object.entries(flt || {}).every(([k, v]) => { const x = typeof v === 'boolean' ? !!r[k] === v : r[k]; return Array.isArray(v) ? v.includes(r[k]) : typeof v === 'boolean' ? x : r[k] === v })
      const AGG = { count: (a) => a.length, sum: (a) => a.reduce((x, y) => x + y, 0), avg: (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0), min: (a) => (a.length ? Math.min(...a) : 0), max: (a) => (a.length ? Math.max(...a) : 0) }
      const r2 = (v) => Math.round((Number(v) || 0) * 100) / 100
      const kpis = bp.dashboard.kpis.map((k) => { const rows = T[k.entity].filter((r) => match(r, k.filter)); return { label: k.label, format: k.format, value: r2(AGG[k.agg](k.agg === 'count' ? rows : rows.map((r) => Number(r[k.field]) || 0))) } })
      const charts = bp.dashboard.charts.map((c) => {
        const e = ENT[c.entity]; const gf = e.fmap[c.group_by]
        const format = c.agg === 'count' ? 'number' : e.fmap[c.field].type === 'money' ? 'money' : 'number'
        const groups = new Map()
        for (const r of T[c.entity].filter((x) => x[c.group_by] != null && match(x, c.filter))) {
          const key = c.bucket ? String(r[c.group_by]).slice(0, 7) : r[c.group_by]
          if (!groups.has(key)) groups.set(key, []); groups.get(key).push(c.agg === 'count' ? 1 : Number(r[c.field]) || 0)
        }
        let data = [...groups.entries()].map(([key, vals]) => {
          let label = String(key)
          if (!c.bucket) { if (gf.type === 'ref') { const t = find(gf.ref, key); label = t ? titleOf(ENT[gf.ref], t) : `#${key}` } else if (gf.type === 'bool') label = key ? 'Yes' : 'No' }
          return { key, label, value: r2(AGG[c.agg](vals)) }
        })
        data = c.bucket ? data.sort((a, b) => (a.key > b.key ? 1 : -1)) : data.sort((a, b) => b.value - a.value)
        return { title: c.title, type: c.type, bucket: c.bucket || null, format, data: data.slice(0, 14) }
      })
      return { kpis, charts }
    },
    subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn) },
    // Preview only: the browser cannot fetch other websites, so the preview shows realistic sample output. The downloaded app scrapes for real.
    async scrape(body) {
      let u; try { u = new URL(/^https?:/i.test(body.url) ? body.url : `https://${body.url}`) } catch { const x = new Error('Enter a valid http(s) web address.'); x.status = 400; throw x }
      await new Promise((ok) => setTimeout(ok, 700))
      const host = u.hostname.replace(/^www\./, ''); const brand = host.split('.')[0].replace(/^./, (c) => c.toUpperCase())
      const n = Math.max(1, Math.min(Number(body.max_pages) || 1, 25))
      const r = { id: scrapeJobs.length + 1, url: u.toString(), title: `${brand} – Official site`, description: `Products, pricing and contact details for ${brand}.`, language: 'en', canonical: u.origin + '/', status: 200,
        meta: { 'og:title': `${brand}`, 'og:type': 'website', keywords: 'products, pricing, services' },
        headings: [{ level: 'h1', text: `Welcome to ${brand}` }, { level: 'h2', text: 'Featured products' }, { level: 'h2', text: 'Pricing' }, { level: 'h3', text: 'Contact us' }],
        links: ['', 'products', 'pricing', 'about', 'contact', 'blog'].map((p) => ({ text: p ? p[0].toUpperCase() + p.slice(1) : 'Home', url: `${u.origin}/${p}`, internal: true })).concat([{ text: 'LinkedIn', url: 'https://www.linkedin.com/', internal: false }]),
        images: [{ src: `${u.origin}/logo.png`, alt: `${brand} logo` }],
        tables: [{ headers: ['Name', 'Price', 'Stock', 'Category'], rows: [['Starter kit', '499', '120', 'Kits'], ['Pro bundle', '1499', '42', 'Bundles'], ['Refill pack', '199', '310', 'Refills'], ['Gift card', '1000', '999', 'Gifts']] }],
        emails: [`sales@${host}`, `support@${host}`], phones: ['+91 98765 43210'],
        structured_data: [{ '@type': 'Organization', name: brand, url: u.origin }],
        fields: Object.fromEntries((body.selectors || []).map((s) => [s.name || s.selector, ['Sample value 1', 'Sample value 2']])),
        word_count: 842, text: '', errors: [], elapsed_ms: 700,
        pages: Array.from({ length: n }, (_, i) => ({ url: i ? `${u.origin}/${['products', 'pricing', 'about', 'contact', 'blog'][(i - 1) % 5]}` : u.toString(), title: i ? `${brand} – page ${i + 1}` : `${brand} – Official site`, status: 200, word_count: 400 + i * 37, h1: `Welcome to ${brand}`, description: '' })),
        preview_note: 'Preview: sample results. The browser preview cannot visit other websites; the downloaded app scrapes the real page on its server.' }
      scrapeJobs.unshift({ id: r.id, url: r.url, status: 'done', title: r.title, pages: n, summary: `${r.links.length} links · 1 tables · 2 emails`, created_by: 'preview', created_at: new Date().toISOString(), result: r })
      return r
    },
    async scrapeJobs() { return { items: scrapeJobs.map(({ result, ...j }) => j) } },
    async scrapeJob(id) { const j = scrapeJobs.find((x) => x.id === id); if (!j) throw new Error('Scrape job not found'); return j.result },
    async scrapeDelete(id) { const i = scrapeJobs.findIndex((x) => x.id === id); if (i >= 0) scrapeJobs.splice(i, 1); return { deleted: true } },
  }
}
