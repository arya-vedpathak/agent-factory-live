import React, { useEffect, useMemo, useState } from 'react'
import { Icon } from './icons'
import { Empty, Modal, Spinner, Tabs, useUI } from './ui'
import { autoMap, download, toCSV } from './csv'

const ATTRS = [['text', 'Text'], ['href', 'Link (href)'], ['src', 'Image (src)'], ['html', 'HTML'], ['content', 'content'], ['title', 'title']]

function ImportTable({ adapter, bp, table, onClose }) {
  const { toast } = useUI()
  const targets = bp.entities
  const [key, setKey] = useState(targets[0]?.key)
  const entity = targets.find((e) => e.key === key)
  const fields = (entity?.fields || []).filter((f) => !f.computed && f.type !== 'ref')
  const [map, setMap] = useState({})
  const [busy, setBusy] = useState(false); const [prog, setProg] = useState(0)
  useEffect(() => { setMap(autoMap(table.headers, fields)) }, [key])
  const run = async () => {
    setBusy(true); let ok = 0, bad = 0
    for (let i = 0; i < table.rows.length; i++) {
      const rec = {}; for (const [n, c] of Object.entries(map)) if (c !== '' && c != null) rec[n] = table.rows[i][c] ?? null
      try { await adapter.create(key, rec); ok++ } catch { bad++ }
      setProg(Math.round(((i + 1) / table.rows.length) * 100))
    }
    setBusy(false); toast(`Imported ${ok} into ${entity.label}${bad ? `, ${bad} skipped (missing or invalid fields)` : ''}`, bad && !ok ? 'err' : 'ok'); if (ok) onClose()
  }
  return <Modal onClose={onClose} wide><div className="modal-head"><h2><Icon name="upload" /> Import scraped table</h2><button className="icon-btn" onClick={onClose}><Icon name="x" /></button></div>
    <div className="modal-body"><label className="field"><label>Import into</label><select value={key} onChange={(e) => setKey(e.target.value)}>{targets.map((e) => <option key={e.key} value={e.key}>{e.label}</option>)}</select></label>
      <p className="muted">{table.rows.length} rows. Match columns to {entity?.label} fields:</p>
      <div className="map-grid">{fields.map((f) => <label key={f.name}><span>{f.label}{f.required && <em>*</em>}</span><select value={map[f.name] ?? ''} onChange={(e) => setMap((m) => ({ ...m, [f.name]: e.target.value === '' ? '' : Number(e.target.value) }))}><option value="">— skip —</option>{table.headers.map((h, i) => <option key={i} value={i}>{h}</option>)}</select></label>)}</div>
      {busy && <div className="progress"><i style={{ width: `${prog}%` }} /></div>}</div>
    <div className="modal-foot"><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy || !Object.keys(map).length} onClick={run}>{busy ? <><Spinner /> {prog}%</> : `Import ${table.rows.length} rows`}</button></div></Modal>
}

export default function Scraper({ adapter, bp }) {
  const { toast, confirm } = useUI()
  const [url, setUrl] = useState(''); const [pages, setPages] = useState(1); const [selectors, setSelectors] = useState([]); const [busy, setBusy] = useState(false)
  const [res, setRes] = useState(null); const [jobs, setJobs] = useState([]); const [tab, setTab] = useState('overview'); const [linkQ, setLinkQ] = useState(''); const [linkKind, setLinkKind] = useState('all'); const [imp, setImp] = useState(null); const [err, setErr] = useState('')
  const loadJobs = async () => { try { setJobs((await adapter.scrapeJobs()).items) } catch { /* ignore */ } }
  useEffect(() => { loadJobs() }, [])
  const run = async (e) => {
    e?.preventDefault(); if (!url.trim()) return
    setBusy(true); setErr('')
    try { const r = await adapter.scrape({ url: url.trim(), max_pages: pages, selectors: selectors.filter((s) => s.selector.trim()) }); setRes(r); setTab('overview'); toast(`Scraped ${r.pages?.length || 1} page${(r.pages?.length || 1) > 1 ? 's' : ''} in ${(r.elapsed_ms / 1000).toFixed(1)}s`); loadJobs() }
    catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  const open = async (id) => { try { setRes(await adapter.scrapeJob(id)); setTab('overview') } catch (x) { toast(x.message, 'err') } }
  const del = async (id) => { if (!(await confirm({ title: 'Delete this scrape?', ok: 'Delete', danger: true }))) return; await adapter.scrapeDelete(id); if (res?.id === id) setRes(null); loadJobs() }
  const links = useMemo(() => (res?.links || []).filter((l) => (linkKind === 'all' || (linkKind === 'internal') === l.internal) && (!linkQ || (l.text + l.url).toLowerCase().includes(linkQ.toLowerCase()))), [res, linkQ, linkKind])
  const fieldCount = res ? Object.keys(res.fields || {}).length : 0
  const exportAll = (kind) => {
    if (!res) return
    const host = (() => { try { return new URL(res.url).hostname } catch { return 'scrape' } })()
    if (kind === 'json') return download(`${host}.json`, JSON.stringify(res, null, 2), 'application/json')
    if (kind === 'links') return download(`${host}-links.csv`, toCSV(['Text', 'URL', 'Internal'], res.links.map((l) => [l.text, l.url, l.internal ? 'yes' : 'no'])))
    if (kind === 'contacts') return download(`${host}-contacts.csv`, toCSV(['Type', 'Value'], [...res.emails.map((e) => ['email', e]), ...res.phones.map((p) => ['phone', p])]))
    if (kind === 'pages') return download(`${host}-pages.csv`, toCSV(['URL', 'Title', 'H1', 'Words', 'Status', 'Description'], res.pages.map((p) => [p.url, p.title, p.h1, p.word_count, p.status, p.description])))
  }
  const tabs = res ? [{ key: 'overview', label: 'Overview', icon: 'info' }, { key: 'links', label: 'Links', icon: 'link', count: res.links.length }, { key: 'tables', label: 'Tables', icon: 'table', count: res.tables.length },
    { key: 'contacts', label: 'Contacts', icon: 'mail', count: res.emails.length + res.phones.length }, { key: 'images', label: 'Images', icon: 'image', count: res.images.length },
    ...(res.pages?.length > 1 ? [{ key: 'pages', label: 'Pages', icon: 'file', count: res.pages.length }] : []), ...(fieldCount ? [{ key: 'fields', label: 'Custom fields', icon: 'code', count: fieldCount }] : []), { key: 'data', label: 'Structured data', icon: 'layers', count: res.structured_data.length }] : []

  return <div className="page">
    <header className="page-head"><div className="page-title"><span className="page-icon"><Icon name="spider" size={20} /></span><div><h1>Web scraper</h1><p className="muted">Pull titles, prices, tables, contacts and links from public web pages, then export or import them into {bp.name}.</p></div></div></header>
    <form className="card scrape-form" onSubmit={run}>
      <div className="scrape-row"><div className="search big"><Icon name="globe" size={18} /><input type="text" inputMode="url" placeholder="https://example.com/products" value={url} onChange={(e) => setUrl(e.target.value)} aria-label="Web address" /></div>
        <label className="pages-pick"><span className="muted small">Pages</span><select value={pages} onChange={(e) => setPages(Number(e.target.value))}>{[1, 3, 5, 10, 25].map((n) => <option key={n} value={n}>{n === 1 ? 'This page' : `Crawl ${n}`}</option>)}</select></label>
        <button className="btn primary lg" disabled={busy || !url.trim()}>{busy ? <><Spinner /> Scraping…</> : <><Icon name="zap" size={16} /> Scrape</>}</button></div>
      <div className="sel-list">{selectors.map((s, i) => <div className="sel-row" key={i}><input placeholder="Field name (e.g. price)" value={s.name} onChange={(e) => setSelectors((a) => a.map((x, j) => (j === i ? { ...x, name: e.target.value } : x)))} /><input placeholder="CSS selector (e.g. .product .price)" value={s.selector} onChange={(e) => setSelectors((a) => a.map((x, j) => (j === i ? { ...x, selector: e.target.value } : x)))} /><select value={s.attr} onChange={(e) => setSelectors((a) => a.map((x, j) => (j === i ? { ...x, attr: e.target.value } : x)))}>{ATTRS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select><button type="button" className="icon-btn" onClick={() => setSelectors((a) => a.filter((_, j) => j !== i))} aria-label="Remove"><Icon name="x" size={15} /></button></div>)}
        <button type="button" className="btn ghost sm" onClick={() => setSelectors((a) => [...a, { name: '', selector: '', attr: 'text' }])}><Icon name="plus" size={14} /> Add custom field (CSS selector)</button></div>
      <p className="muted small fine"><Icon name="shield" size={13} /> Respects robots.txt, never visits private networks. Only scrape sites whose terms allow it.</p>
      {err && <div className="banner err"><Icon name="alert" size={16} />{err}</div>}
    </form>

    <div className="scrape-layout">
      <div className="scrape-main">{!res ? <div className="card"><Empty icon="spider" title="No results yet" body="Enter a web address above. Results include SEO details, all links, tables, emails, phone numbers, images and product data (JSON-LD)." /></div> :
        <div className="card">
          <div className="result-head"><div><h3>{res.title || res.url}</h3><a href={res.url} target="_blank" rel="noreferrer" className="muted small">{res.url} <Icon name="external" size={12} /></a></div>
            <div className="head-actions"><button className="btn sm" onClick={() => exportAll('json')}><Icon name="download" size={14} /> JSON</button>{res.pages?.length > 1 && <button className="btn sm" onClick={() => exportAll('pages')}><Icon name="download" size={14} /> Pages CSV</button>}</div></div>
          {res.preview_note && <div className="banner info"><Icon name="info" size={16} />{res.preview_note}</div>}
          <Tabs tabs={tabs} value={tab} onChange={setTab} />
          <div className="tab-body">
            {tab === 'overview' && <div className="ov-grid">
              <div className="ov-stats">{[['Words', res.word_count], ['Links', res.links.length], ['Tables', res.tables.length], ['Images', res.images.length], ['Emails', res.emails.length], ['Time', `${(res.elapsed_ms / 1000).toFixed(1)}s`]].map(([l, v]) => <div key={l} className="ov-stat"><span className="muted small">{l}</span><b>{v}</b></div>)}</div>
              <dl className="details">{[['Title', res.title], ['Description', res.description], ['Language', res.language], ['Canonical', res.canonical], ...Object.entries(res.meta || {}).filter(([k]) => /og:|twitter:|keywords|author|robots/.test(k)).slice(0, 10)].filter(([, v]) => v).map(([k, v]) => <div key={k} className="wide"><dt>{k}</dt><dd>{String(v)}</dd></div>)}</dl>
              {res.headings.length > 0 && <><h4>Headings</h4><ul className="heads">{res.headings.slice(0, 30).map((h, i) => <li key={i} className={h.level}><span className="chip">{h.level.toUpperCase()}</span>{h.text}</li>)}</ul></>}
              {res.errors?.length > 0 && <><h4>Skipped pages</h4><ul className="err-list">{res.errors.map((e, i) => <li key={i}>{e.url}: {e.error}</li>)}</ul></>}</div>}
            {tab === 'links' && <><div className="toolbar"><div className="search"><Icon name="search" size={15} /><input placeholder="Filter links…" value={linkQ} onChange={(e) => setLinkQ(e.target.value)} /></div><div className="seg">{['all', 'internal', 'external'].map((k) => <button key={k} className={linkKind === k ? 'on' : ''} onClick={() => setLinkKind(k)}>{k}</button>)}</div><div className="spacer" /><button className="btn sm" onClick={() => exportAll('links')}><Icon name="download" size={14} /> CSV</button></div>
              <div className="table-scroll"><table><thead><tr><th>Text</th><th>URL</th><th>Type</th></tr></thead><tbody>{links.slice(0, 300).map((l, i) => <tr key={i}><td>{l.text || <span className="muted">—</span>}</td><td><a href={l.url} target="_blank" rel="noreferrer">{l.url.replace(/^https?:\/\//, '').slice(0, 70)}</a></td><td><span className={`chip ${l.internal ? '' : 'alt'}`}>{l.internal ? 'internal' : 'external'}</span></td></tr>)}</tbody></table></div></>}
            {tab === 'tables' && (res.tables.length ? res.tables.map((t, ti) => <div key={ti} className="scraped-table"><div className="card-head"><h4>Table {ti + 1} <span className="muted small">{t.rows.length} rows</span></h4><div className="head-actions"><button className="btn sm" onClick={() => download(`table-${ti + 1}.csv`, toCSV(t.headers, t.rows))}><Icon name="download" size={14} /> CSV</button><button className="btn sm primary" onClick={() => setImp(t)}><Icon name="upload" size={14} /> Import into a module</button></div></div>
              <div className="table-scroll"><table><thead><tr>{t.headers.map((h, i) => <th key={i}>{h}</th>)}</tr></thead><tbody>{t.rows.slice(0, 50).map((r, i) => <tr key={i}>{t.headers.map((_, j) => <td key={j}>{r[j]}</td>)}</tr>)}</tbody></table></div></div>) : <Empty icon="table" title="No tables on this page" body="Use a custom CSS selector to pull repeating items like product cards." />)}
            {tab === 'contacts' && <div className="contacts"><div><h4><Icon name="mail" size={15} /> Emails</h4>{res.emails.length ? <ul className="chips">{res.emails.map((e) => <li key={e}><a href={`mailto:${e}`}>{e}</a></li>)}</ul> : <p className="muted">None found</p>}</div><div><h4><Icon name="phone" size={15} /> Phone numbers</h4>{res.phones.length ? <ul className="chips">{res.phones.map((p) => <li key={p}><a href={`tel:${p.replace(/\s/g, '')}`}>{p}</a></li>)}</ul> : <p className="muted">None found</p>}</div>{(res.emails.length + res.phones.length) > 0 && <button className="btn sm" onClick={() => exportAll('contacts')}><Icon name="download" size={14} /> Export contacts CSV</button>}</div>}
            {tab === 'images' && (res.images.length ? <div className="img-grid">{res.images.slice(0, 60).map((im, i) => <a key={i} href={im.src} target="_blank" rel="noreferrer" title={im.alt}><img src={im.src} alt={im.alt} loading="lazy" referrerPolicy="no-referrer" /><span>{im.alt || im.src.split('/').pop()}</span></a>)}</div> : <Empty icon="image" title="No images found" />)}
            {tab === 'pages' && <div className="table-scroll"><table><thead><tr><th>Page</th><th>H1</th><th className="num">Words</th><th>Status</th></tr></thead><tbody>{res.pages.map((p, i) => <tr key={i}><td><b>{p.title || '—'}</b><br /><a className="small" href={p.url} target="_blank" rel="noreferrer">{p.url.replace(/^https?:\/\//, '').slice(0, 60)}</a></td><td>{p.h1}</td><td className="num">{p.word_count}</td><td><span className="chip">{p.status}</span></td></tr>)}</tbody></table></div>}
            {tab === 'fields' && <div className="fields-out">{Object.entries(res.fields).map(([k, v]) => <div key={k} className="field-out"><div className="card-head"><h4>{k}</h4>{Array.isArray(v) && <span className="muted small">{v.length} matches</span>}</div>{Array.isArray(v) ? (v.length ? <ol>{v.slice(0, 100).map((x, i) => <li key={i}>{String(x)}</li>)}</ol> : <p className="muted">No match. Check the selector.</p>) : <pre>{JSON.stringify(v, null, 2)}</pre>}</div>)}
              {Object.values(res.fields).some(Array.isArray) && <button className="btn sm" onClick={() => { const ks = Object.keys(res.fields).filter((k) => Array.isArray(res.fields[k])); const n = Math.max(...ks.map((k) => res.fields[k].length)); const t = { headers: ks, rows: Array.from({ length: n }, (_, i) => ks.map((k) => res.fields[k][i] ?? '')) }; setImp(t) }}><Icon name="upload" size={14} /> Import these fields into a module</button>}</div>}
            {tab === 'data' && (res.structured_data.length ? <pre className="json">{JSON.stringify(res.structured_data, null, 2).slice(0, 60000)}</pre> : <Empty icon="layers" title="No structured data" body="This page has no JSON-LD (often used for products, prices, reviews and organisations)." />)}
          </div></div>}</div>
      <aside className="card scrape-history"><div className="card-head"><h3>History</h3><button className="icon-btn sm" onClick={loadJobs} aria-label="Refresh"><Icon name="refresh" size={15} /></button></div>
        {jobs.length ? <ul className="job-list">{jobs.map((j) => <li key={j.id} className={res?.id === j.id ? 'on' : ''}><button onClick={() => open(j.id)}><b>{j.title || j.url}</b><span className="muted small">{j.summary}</span><span className="muted small">{j.created_by || ''} {j.created_at ? `· ${new Date(j.created_at.replace(' ', 'T')).toLocaleString([], { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })}` : ''}</span></button><button className="icon-btn sm danger" onClick={() => del(j.id)} aria-label="Delete"><Icon name="trash" size={14} /></button></li>)}</ul> : <p className="muted small pad">Past scrapes are saved here for the whole team.</p>}</aside>
    </div>
    {imp && <ImportTable adapter={adapter} bp={bp} table={imp} onClose={() => setImp(null)} />}
  </div>
}
