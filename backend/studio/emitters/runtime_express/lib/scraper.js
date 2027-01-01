// Web scraper module: fetch a public page (or crawl a few pages of one site) and extract structured data.
// Extracts title, SEO tags, headings, links, images, tables, emails, phones, JSON-LD and custom CSS selectors.
// Safety: http/https only, private/loopback/link-local addresses refused (SCRAPER_ALLOW_PRIVATE=true to allow), every redirect
// re-checked, 15 s timeout, 3 MB per page, robots.txt respected (SCRAPER_RESPECT_ROBOTS=false to disable), max 25 pages.
const dns = require('dns').promises
const net = require('net')
const cheerio = require('cheerio')
const { db } = require('./db')
const { HttpError } = require('./crud')

const UA = 'Mozilla/5.0 (compatible; AppScraper/1.0; +https://example.com/bot)'
const MAX_BYTES = 3 * 1024 * 1024
const TIMEOUT = 15000
const MAX_PAGES = 25
const flag = (name, d) => (process.env[name] === undefined ? d : ['1', 'true', 'yes'].includes(String(process.env[name]).toLowerCase()))

function isPrivate(ip) {
  if (net.isIPv4(ip)) {
    const [a, b] = ip.split('.').map(Number)
    return a === 10 || a === 127 || a === 0 || (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127) || a >= 224
  }
  const v = ip.toLowerCase()
  if (v.startsWith('::ffff:')) return isPrivate(v.slice(7))
  return v === '::1' || v === '::' || v.startsWith('fc') || v.startsWith('fd') || v.startsWith('fe80')
}

async function checkUrl(raw) {
  let url = String(raw || '').trim()
  if (!/^https?:\/\//i.test(url)) url = 'https://' + url
  let u
  try { u = new URL(url) } catch { throw new HttpError(400, 'Enter a valid http(s) web address.') }
  if (!['http:', 'https:'].includes(u.protocol) || !u.hostname) throw new HttpError(400, 'Enter a valid http(s) web address.')
  if (!flag('SCRAPER_ALLOW_PRIVATE', false)) {
    const host = u.hostname.replace(/^\[|\]$/g, '')
    let addrs
    try { addrs = net.isIP(host) ? [{ address: host }] : await dns.lookup(host, { all: true }) } catch { throw new HttpError(400, `Could not find the website ${host}.`) }
    if (addrs.some((a) => isPrivate(a.address))) throw new HttpError(400, 'That address points to a private or local network, which the scraper does not access.')
  }
  return u.toString()
}

async function fetchPage(url) {
  for (let hop = 0; hop < 6; hop++) {
    url = await checkUrl(url)
    const ctrl = new AbortController(); const t = setTimeout(() => ctrl.abort(), TIMEOUT)
    let res
    try { res = await fetch(url, { redirect: 'manual', signal: ctrl.signal, headers: { 'User-Agent': UA, Accept: 'text/html,application/xhtml+xml' } }) }
    catch (e) { clearTimeout(t); throw new HttpError(e.name === 'AbortError' ? 504 : 502, e.name === 'AbortError' ? 'The website took too long to answer.' : 'Could not load the page.') }
    if (res.status >= 300 && res.status < 400 && res.headers.get('location')) { clearTimeout(t); url = new URL(res.headers.get('location'), url).toString(); continue }
    const ctype = res.headers.get('content-type') || ''
    if (res.status >= 400) { clearTimeout(t); return { url, body: '', status: res.status, ctype } }
    if (ctype && !/html|xml|text|json/i.test(ctype)) { clearTimeout(t); throw new HttpError(415, `The page is not HTML (it is ${ctype.split(';')[0]}).`) }
    const chunks = []; let size = 0
    try { for await (const c of res.body) { size += c.length; if (size > MAX_BYTES) break; chunks.push(c) } } catch { /* partial body is fine */ } finally { clearTimeout(t) }
    return { url, body: Buffer.concat(chunks).toString('utf8'), status: res.status, ctype }
  }
  throw new HttpError(508, 'Too many redirects.')
}

async function robotsAllows(url, cache) {
  if (!flag('SCRAPER_RESPECT_ROBOTS', true)) return true
  const u = new URL(url); const root = `${u.protocol}//${u.host}`
  if (!(root in cache)) {
    let rules = []
    try {
      const r = await fetchPage(root + '/robots.txt')
      if (r.status < 400) {
        let applies = false
        for (const line of r.body.split(/\r?\n/)) {
          const [k, ...rest] = line.split(':'); const v = rest.join(':').trim(); const key = (k || '').trim().toLowerCase()
          if (key === 'user-agent') applies = v === '*' || /appscraper/i.test(v)
          else if (applies && key === 'disallow' && v) rules.push({ allow: false, path: v })
          else if (applies && key === 'allow' && v) rules.push({ allow: true, path: v })
        }
      }
    } catch { rules = [] }
    cache[root] = rules
  }
  const path = new URL(url).pathname
  const match = cache[root].filter((r) => path.startsWith(r.path.replace(/\*.*$/, ''))).sort((a, b) => b.path.length - a.path.length)[0]
  return !match || match.allow
}

const clean = (s, n = 500) => String(s || '').replace(/\s+/g, ' ').trim().slice(0, n)
const EMAIL = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g
const PHONE = /(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4,5}/g

function extract(html, url, selectors = []) {
  const $ = cheerio.load(html)
  const meta = {}
  $('meta').each((_, m) => { const k = $(m).attr('name') || $(m).attr('property'); const c = $(m).attr('content'); if (k && c && Object.keys(meta).length < 40) meta[k.toLowerCase().slice(0, 60)] = clean(c, 400) })
  const jsonld = []
  $('script[type="application/ld+json"]').slice(0, 10).each((_, s) => { try { jsonld.push(JSON.parse($(s).text())) } catch { /* ignore */ } })
  const fields = {}
  for (const sel of (selectors || []).slice(0, 20)) {
    const css = String(sel.selector || '').trim(); if (!css) continue
    const name = clean(sel.name || css, 60); const attr = String(sel.attr || 'text')
    let found
    try { found = $(css).slice(0, 500).toArray() } catch { fields[name] = { error: 'Invalid CSS selector' }; continue }
    const val = (el) => attr === 'text' ? clean($(el).text(), 2000) : attr === 'html' ? String($.html(el)).slice(0, 5000) : (() => { const v = $(el).attr(attr); return ['href', 'src'].includes(attr) && v ? new URL(v, url).toString() : v ?? null })()
    fields[name] = sel.multiple === false ? (found[0] ? val(found[0]) : null) : found.map(val)
  }
  const title = clean($('title').first().text() || meta['og:title'], 300)
  const lang = $('html').attr('lang') || ''
  const canonicalHref = $('link[rel="canonical"]').attr('href')
  $('script,style,noscript,template,svg').remove()
  const host = new URL(url).host
  const links = []; const seen = new Set()
  $('a[href]').each((_, a) => {
    if (links.length >= 300) return false
    let href; try { href = new URL($(a).attr('href'), url); href.hash = ''; href = href.toString() } catch { return }
    if (!href.startsWith('http') || seen.has(href)) return
    seen.add(href); links.push({ text: clean($(a).text(), 160), url: href, internal: new URL(href).host === host })
  })
  const images = $('img[src]').slice(0, 120).toArray().map((i) => { let src = $(i).attr('src'); try { src = new URL(src, url).toString() } catch { /* keep */ } return { src, alt: clean($(i).attr('alt'), 200) } })
  const tables = []
  $('table').slice(0, 10).each((_, t) => {
    const rows = $(t).find('tr').slice(0, 300).toArray().map((tr) => $(tr).find('th,td').toArray().map((c) => clean($(c).text(), 300))).filter((r) => r.some(Boolean))
    if (!rows.length) return
    const hasHead = $(t).find('thead').length || $(t).find('th').length
    tables.push(hasHead ? { headers: rows[0], rows: rows.slice(1) } : { headers: rows[0].map((_, i) => `Column ${i + 1}`), rows })
  })
  const headings = $('h1,h2,h3').slice(0, 80).toArray().map((h) => ({ level: h.tagName.toLowerCase(), text: clean($(h).text(), 300) })).filter((h) => h.text)
  const text = clean($('body').text() || $.root().text(), 200000)
  const phones = [...new Set((text.match(PHONE) || []).map((p) => p.trim()).filter((p) => { const d = p.replace(/\D/g, ''); return d.length >= 10 && d.length <= 13 }))].sort().slice(0, 30)
  return {
    url, title, description: meta.description || meta['og:description'] || '', language: lang,
    canonical: canonicalHref ? new URL(canonicalHref, url).toString() : '', meta, headings, links, images, tables,
    emails: [...new Set(text.match(EMAIL) || [])].sort().slice(0, 50), phones, structured_data: jsonld, fields,
    word_count: text ? text.split(' ').length : 0, text: text.slice(0, 4000),
  }
}

async function migrate() {
  if (await db.schema.hasTable('app_scrape_jobs')) return
  await db.schema.createTable('app_scrape_jobs', (t) => {
    t.increments('id'); t.string('url', 1000).notNullable(); t.string('status', 20).notNullable(); t.string('title', 500); t.integer('pages').defaultTo(1)
    t.string('summary', 500); t.text('result'); t.string('created_by', 200); t.timestamp('created_at').defaultTo(db.fn.now())
  })
}

async function run(body, userEmail) {
  const selectors = Array.isArray(body?.selectors) ? body.selectors : []
  const maxPages = Math.max(1, Math.min(Number(body?.max_pages) || 1, MAX_PAGES))
  const started = Date.now()
  const start = await checkUrl(body?.url)
  const pages = []; const errors = []; const robots = {}; const queue = [start]; const seen = new Set()
  while (queue.length && pages.length < maxPages && Date.now() - started < 90000) {
    const u = queue.shift(); if (seen.has(u)) continue; seen.add(u)
    if (!(await robotsAllows(u, robots))) { errors.push({ url: u, error: "Blocked by the site's robots.txt" }); continue }
    let r
    try { r = await fetchPage(u) } catch (e) { if (!pages.length && seen.size === 1) throw e; errors.push({ url: u, error: e.detail || e.message }); continue }
    if (r.status >= 400) { if (!pages.length && seen.size === 1) throw new HttpError(502, `The website answered with HTTP ${r.status}.`); errors.push({ url: u, error: `HTTP ${r.status}` }); continue }
    const data = { ...extract(r.body, r.url, selectors), status: r.status }
    pages.push(data)
    if (maxPages > 1) { for (const l of data.links) if (l.internal && !seen.has(l.url) && !queue.includes(l.url)) queue.push(l.url); await new Promise((ok) => setTimeout(ok, 300)) }
  }
  if (!pages.length) throw new HttpError(422, errors[0]?.error || 'Nothing could be scraped.')
  const first = pages[0]
  const result = { ...first, pages: pages.map((p) => ({ url: p.url, title: p.title, status: p.status, word_count: p.word_count, h1: (p.headings.find((h) => h.level === 'h1') || {}).text || '', description: p.description })), errors, elapsed_ms: Date.now() - started }
  const summary = `${first.links.length} links · ${first.tables.length} tables · ${first.emails.length} emails${pages.length > 1 ? ` · ${pages.length} pages` : ''}`
  const [row] = await db('app_scrape_jobs').insert({ url: start, status: 'done', title: first.title.slice(0, 500), pages: pages.length, summary, result: JSON.stringify(result), created_by: userEmail || null }).returning('id')
  return { id: typeof row === 'object' ? row.id : row, created_by: userEmail || null, ...result }
}

async function listJobs(limit = 50) {
  const items = await db('app_scrape_jobs').select('id', 'url', 'status', 'title', 'pages', 'summary', 'created_by', 'created_at').orderBy('id', 'desc').limit(Math.max(1, Math.min(Number(limit) || 50, 200)))
  return { items: items.map((r) => ({ ...r, created_at: String(r.created_at || '') })) }
}
async function getJob(id) {
  const r = await db('app_scrape_jobs').where({ id }).first()
  if (!r) throw new HttpError(404, 'Scrape job not found')
  return { id: r.id, created_by: r.created_by, created_at: String(r.created_at || ''), ...JSON.parse(r.result || '{}') }
}
async function deleteJob(id) {
  const n = await db('app_scrape_jobs').where({ id }).del()
  if (!n) throw new HttpError(404, 'Scrape job not found')
  return { deleted: true }
}

module.exports = { run, listJobs, getJob, deleteJob, extract, migrate, checkUrl, isPrivate }
