import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Icon } from './icons'
import { Avatar, Badge, Empty, Menu, Modal, Skeleton, SlideOver, Spinner, Switch, Tabs, useUI } from './ui'
import { fmtField, money } from './format'
import { autoMap, download, parseCSV, toCSV } from './csv'
import { store } from './theme'

const NUMERIC = ['money', 'int', 'float', 'percent']
export const useLive = (adapter, keys, fn) => { const ref = useRef(fn); ref.current = fn; useEffect(() => adapter.subscribe((k) => { if (!keys || keys.includes(k)) ref.current(k) }), [adapter, keys && keys.join(',')]) }
const titleOf = (e, r) => String(r?.[e.title_field] ?? `${e.singular} #${r?.id}`)

export function Cell({ f, row, strong }) {
  const v = row[f.name]
  if (f.type === 'enum') return <Badge f={f} v={v} />
  if (f.type === 'ref') return v != null ? <span className="ref-chip">{row._labels?.[f.name] || '—'}</span> : <span className="muted">—</span>
  if (f.type === 'bool') return <span className={`yes-no ${v ? 'on' : ''}`}><i />{v ? 'Yes' : 'No'}</span>
  if (f.type === 'email' && v) return <a href={`mailto:${v}`} onClick={(e) => e.stopPropagation()}>{v}</a>
  if (f.type === 'url' && v) return <a href={v} target="_blank" rel="noreferrer" onClick={(e) => e.stopPropagation()}>{String(v).replace(/^https?:\/\//, '').slice(0, 40)}</a>
  if (f.type === 'percent' && v != null) return <span className="pct"><span className="pct-bar"><i style={{ width: `${Math.max(0, Math.min(100, v))}%` }} /></span>{fmtField(f, v)}</span>
  return <span className={`${NUMERIC.includes(f.type) ? 'num' : ''} ${strong ? 'strong' : ''}`}>{fmtField(f, v)}</span>
}

// ---------------- form ----------------
function Field({ f, value, onChange, error, options }) {
  const common = { id: `f_${f.name}`, value: value ?? '', onChange: (e) => onChange(e.target.value), 'aria-invalid': !!error }
  let input
  if (f.type === 'enum') input = <select {...common}><option value="">Select…</option>{f.options.map((o) => <option key={o}>{o}</option>)}</select>
  else if (f.type === 'ref') input = <select {...common}><option value="">{options ? 'Select…' : 'Loading…'}</option>{(options || []).map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</select>
  else if (f.type === 'bool') input = <Switch checked={!!value} onChange={onChange} label={value ? 'Yes' : 'No'} />
  else if (f.type === 'text') input = <textarea rows="4" {...common} />
  else if (f.type === 'date') input = <input type="date" {...common} />
  else if (f.type === 'datetime') input = <input type="datetime-local" {...common} />
  else if (NUMERIC.includes(f.type)) input = <div className="affix">{f.type === 'money' && <span>{money(0).replace(/[\d.,\s]/g, '').slice(0, 3)}</span>}<input type="number" inputMode="decimal" step={f.type === 'int' ? '1' : 'any'} {...common} />{f.type === 'percent' && <span>%</span>}</div>
  else input = <input type={f.type === 'email' ? 'email' : f.type === 'url' ? 'url' : f.type === 'phone' ? 'tel' : 'text'} {...common} placeholder={f.type === 'email' ? 'name@company.com' : f.type === 'url' ? 'https://' : ''} />
  return <div className={`field ${error ? 'bad' : ''} ${f.type === 'text' ? 'wide' : ''}`}><label htmlFor={`f_${f.name}`}>{f.label}{f.required && <em>*</em>}</label>{input}{error && <small className="err">{error}</small>}</div>
}

export function RecordForm({ adapter, entity, row, preset, onClose, onSaved }) {
  const { toast } = useUI()
  const editable = entity.fields.filter((f) => !f.computed)
  const init = () => { const v = {}; for (const f of editable) v[f.name] = row ? row[f.name] : preset?.[f.name] ?? (f.default === 'today' ? (f.type === 'datetime' ? new Date().toISOString().slice(0, 16) : new Date().toISOString().slice(0, 10)) : f.default ?? (f.type === 'bool' ? false : '')); return v }
  const [vals, setVals] = useState(init); const [errors, setErrors] = useState({}); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const [opts, setOpts] = useState({})
  const dirty = useRef(false)
  useEffect(() => { editable.filter((f) => f.type === 'ref').forEach(async (f) => { try { const o = await adapter.options(f.ref); setOpts((p) => ({ ...p, [f.name]: o })) } catch { setOpts((p) => ({ ...p, [f.name]: [] })) } }) }, [])
  const required = editable.filter((f) => f.required); const optional = editable.filter((f) => !f.required)
  const save = async (e) => {
    e.preventDefault(); setBusy(true); setErrors({}); setMsg('')
    try {
      const body = {}; for (const f of editable) body[f.name] = vals[f.name] === '' ? null : vals[f.name]
      const saved = row ? await adapter.update(entity.key, row.id, body) : await adapter.create(entity.key, body)
      toast(row ? `${entity.singular} updated` : `${entity.singular} created`); onSaved(saved)
    } catch (x) { setErrors(x.errors || {}); setMsg(x.message) } finally { setBusy(false) }
  }
  const tryClose = () => { if (!dirty.current || window.confirm('Discard unsaved changes?')) onClose() }
  const computed = entity.fields.filter((f) => f.computed)
  const set = (name, v) => { dirty.current = true; setVals((p) => ({ ...p, [name]: v })); setErrors((p) => ({ ...p, [name]: undefined })) }
  return <SlideOver onClose={tryClose}><form className="slide-form" onSubmit={save}>
    <header className="slide-head"><div className="slide-title"><span className="slide-icon"><Icon name={row ? 'edit' : 'plus'} /></span><div><h2>{row ? `Edit ${entity.singular.toLowerCase()}` : `New ${entity.singular.toLowerCase()}`}</h2><p className="muted">{row ? titleOf(entity, row) : `Add a record to ${entity.label}`}</p></div></div><button type="button" className="icon-btn" onClick={tryClose} aria-label="Close"><Icon name="x" /></button></header>
    <div className="slide-body">
      {required.length > 0 && <section className="form-sec"><h4>Required</h4><div className="grid">{required.map((f) => <Field key={f.name} f={f} value={vals[f.name]} error={errors[f.name]} options={opts[f.name]} onChange={(v) => set(f.name, v)} />)}</div></section>}
      {optional.length > 0 && <section className="form-sec"><h4>Details</h4><div className="grid">{optional.map((f) => <Field key={f.name} f={f} value={vals[f.name]} error={errors[f.name]} options={opts[f.name]} onChange={(v) => set(f.name, v)} />)}</div></section>}
      {computed.length > 0 && <div className="hint"><Icon name="sparkles" size={15} /> Calculated automatically: {computed.map((f) => f.label).join(', ')}.</div>}
      {msg && <div className="banner err"><Icon name="alert" size={16} />{msg}</div>}
    </div>
    <footer className="slide-foot"><button type="button" className="btn" onClick={tryClose}>Cancel</button><button className="btn primary" disabled={busy}>{busy ? <><Spinner /> Saving…</> : <><Icon name="check" size={16} /> {row ? 'Save changes' : `Create ${entity.singular.toLowerCase()}`}</>}</button></footer>
  </form></SlideOver>
}

// ---------------- record detail ----------------
export function RecordDrawer({ adapter, bp, entity, id, onClose, onEdit, onDeleted, onDuplicate, go }) {
  const { toast, confirm } = useUI()
  const [row, setRow] = useState(null); const [children, setChildren] = useState([]); const [err, setErr] = useState(''); const [tab, setTab] = useState('overview'); const [addChild, setAddChild] = useState(null)
  const load = useCallback(async () => {
    try { setRow(await adapter.get(entity.key, id)) } catch (x) { setErr(x.message); return }
    const kids = []
    for (const ce of bp.entities) for (const f of ce.fields) if (f.type === 'ref' && f.ref === entity.key) { const r = await adapter.list(ce.key, { [f.name]: id, page_size: 8 }); kids.push({ ce, f, ...r }) }
    setChildren(kids)
  }, [adapter, entity, id, bp])
  useEffect(() => { load() }, [load]); useLive(adapter, null, load)
  const del = async () => {
    if (!(await confirm({ title: `Delete this ${entity.singular.toLowerCase()}?`, body: 'This cannot be undone.', ok: 'Delete', danger: true }))) return
    try { await adapter.remove(entity.key, id); toast(`${entity.singular} deleted`); onDeleted() } catch (x) { toast(x.message, 'err') }
  }
  const status = entity.fields.find((f) => f.type === 'enum'); const moneys = entity.fields.filter((f) => f.type === 'money'); const money1 = moneys.find((f) => f.computed) || moneys.find((f) => /total|amount|value|revenue|selling|price|balance/.test(f.name) && !/cost/.test(f.name)) || moneys[0]
  const related = children.filter((c) => c.total || true)
  const ents = Object.fromEntries(bp.entities.map((e) => [e.key, { ...e, fmap: Object.fromEntries(e.fields.map((f) => [f.name, f])) }]))
  return <SlideOver onClose={onClose} width={620}>
    <header className="slide-head rec-head">{row ? <div className="slide-title"><Avatar text={titleOf(entity, row)} size={44} /><div><h2>{titleOf(entity, row)}</h2><p className="muted">{entity.singular} · #{row.id}{status && row[status.name] ? <> · <Badge f={status} v={row[status.name]} /></> : null}</p></div></div> : <div className="slide-title"><Spinner /></div>}
      <div className="rec-actions">{row && <><button className="icon-btn" title="Duplicate" onClick={() => onDuplicate(row)}><Icon name="copy" size={17} /></button><button className="icon-btn danger" title="Delete" onClick={del}><Icon name="trash" size={17} /></button><button className="btn primary sm" onClick={() => onEdit(row)}><Icon name="edit" size={15} /> Edit</button></>}<button className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="x" /></button></div></header>
    {err && <div className="banner err m16"><Icon name="alert" size={16} />{err}</div>}
    {row && <>
      {money1 && <div className="rec-hero"><span className="muted">{money1.label}</span><b>{fmtField(money1, row[money1.name])}</b></div>}
      <div className="px16"><Tabs value={tab} onChange={setTab} tabs={[{ key: 'overview', label: 'Overview', icon: 'info' }, { key: 'related', label: 'Related', icon: 'link', count: related.reduce((s, c) => s + c.total, 0) }, { key: 'activity', label: 'Activity', icon: 'clock' }]} /></div>
      <div className="slide-body">
        {tab === 'overview' && <dl className="details">{entity.fields.map((f) => <div key={f.name} className={f.type === 'text' ? 'wide' : ''}><dt>{f.label}{f.computed && <span className="auto">auto</span>}</dt><dd><Cell f={f} row={row} /></dd></div>)}</dl>}
        {tab === 'related' && (related.length ? related.map(({ ce, f, items, total }) => <section key={ce.key + f.name} className="related"><div className="related-head"><h4><Icon name="link" size={14} /> {ce.label} <span className="count">{total}</span></h4><button className="btn sm" onClick={() => setAddChild({ ce, f })}><Icon name="plus" size={14} /> Add</button></div>
          {items.length ? <ul className="mini">{items.map((r) => <li key={r.id} onClick={() => go(`#/e/${ce.key}?open=${r.id}`)}><Avatar text={titleOf(ce, r)} size={26} /><span>{titleOf(ce, r)}</span><span className="muted">{(() => { const m = ce.fields.find((x) => x.type === 'money' && !x.rollup); const s = ce.fields.find((x) => x.type === 'enum'); return m ? fmtField(m, r[m.name]) : s ? r[s.name] : '' })()}</span><Icon name="chevronRight" size={15} /></li>)}</ul> : <p className="muted small pad">No {ce.label.toLowerCase()} yet.</p>}</section>) : <Empty icon="link" title="Nothing linked" body="No other module refers to this record." />)}
        {tab === 'activity' && <ul className="timeline"><li><i className="dot ok" /><div><b>Created</b><span className="muted">{row.created_at ? new Date(row.created_at).toLocaleString() : '—'}</span></div></li><li><i className="dot" /><div><b>Last updated</b><span className="muted">{row.updated_at ? new Date(row.updated_at).toLocaleString() : '—'}</span></div></li></ul>}
      </div></>}
    {addChild && <RecordForm adapter={adapter} entity={ents[addChild.ce.key]} preset={{ [addChild.f.name]: id }} onClose={() => setAddChild(null)} onSaved={() => { setAddChild(null); load() }} />}
  </SlideOver>
}

// ---------------- kanban ----------------
function Kanban({ adapter, entity, rows, reload, open }) {
  const { toast } = useUI()
  const field = entity.fmap[entity.kanban]; const [over, setOver] = useState(null)
  const onDrop = async (e, opt) => { setOver(null); const id = Number(e.dataTransfer.getData('text/plain')); if (!id) return; try { await adapter.update(entity.key, id, { [field.name]: opt }); toast(`Moved to ${opt}`); reload() } catch (x) { toast(x.message, 'err') } }
  const money1 = entity.fields.find((x) => x.type === 'money')
  return <div className="kanban">{field.options.map((opt, oi) => { const items = rows.filter((r) => r[field.name] === opt); const sum = money1 ? items.reduce((s, r) => s + (Number(r[money1.name]) || 0), 0) : null
    return <div className={`col ${over === opt ? 'over' : ''}`} key={opt} onDragOver={(e) => { e.preventDefault(); setOver(opt) }} onDragLeave={() => setOver(null)} onDrop={(e) => onDrop(e, opt)}>
      <div className="col-head"><Badge f={field} v={opt} /><span className="count">{items.length}</span>{sum != null && <span className="muted small col-sum">{fmtField(money1, sum)}</span>}</div>
      <div className="col-body">{items.map((r) => <div className="kcard" key={r.id} draggable onDragStart={(e) => e.dataTransfer.setData('text/plain', String(r.id))} onClick={() => open(r.id)}>
        <div className="kcard-top"><b>{titleOf(entity, r)}</b></div>
        {entity.list.filter((c) => c !== entity.title_field && c !== field.name && c !== money1?.name).slice(0, 2).map((c) => { const f = entity.fmap[c]; const v = f.type === 'ref' ? r._labels?.[c] : fmtField(f, r[c]); return v && v !== '—' ? <div className="kmeta" key={c}><span className="muted">{f.label}</span><span>{v}</span></div> : null })}
        {money1 && r[money1.name] != null && <div className="kmoney">{fmtField(money1, r[money1.name])}</div>}</div>)}
        {!items.length && <div className="col-empty">Drop here</div>}</div></div> })}</div>
}

// ---------------- import ----------------
function ImportDialog({ adapter, entity, onClose, onDone }) {
  const { toast } = useUI()
  const [rows, setRows] = useState(null); const [map, setMap] = useState({}); const [busy, setBusy] = useState(false); const [report, setReport] = useState(null); const [prog, setProg] = useState(0)
  const fields = entity.fields.filter((f) => !f.computed && f.type !== 'ref')
  const pick = async (file) => { const data = parseCSV(await file.text()); if (data.length < 2) { toast('That file has no data rows.', 'err'); return } setRows(data); setMap(autoMap(data[0], fields)) }
  const run = async () => {
    setBusy(true); let ok = 0; const errs = []
    const body = rows.slice(1)
    for (let i = 0; i < body.length; i++) {
      const rec = {}; for (const [name, col] of Object.entries(map)) if (col !== '' && col != null) rec[name] = body[i][col] ?? null
      try { await adapter.create(entity.key, rec); ok++ } catch (x) { errs.push({ row: i + 2, msg: x.errors ? Object.values(x.errors).join('; ') : x.message }) }
      setProg(Math.round(((i + 1) / body.length) * 100))
    }
    setBusy(false); setReport({ ok, errs }); if (ok) onDone()
  }
  return <Modal onClose={onClose} wide><div className="modal-head"><h2><Icon name="upload" /> Import {entity.label.toLowerCase()} from CSV</h2><button className="icon-btn" onClick={onClose}><Icon name="x" /></button></div>
    <div className="modal-body">
      {!rows && <label className="dropzone"><Icon name="upload" size={26} /><b>Choose a CSV file</b><span className="muted">First row = column names. Exported files from this app re-import as-is.</span><input type="file" accept=".csv,text/csv" onChange={(e) => e.target.files[0] && pick(e.target.files[0])} /></label>}
      {rows && !report && <><p className="muted">{rows.length - 1} rows found. Match columns to fields:</p>
        <div className="map-grid">{fields.map((f) => <label key={f.name}><span>{f.label}{f.required && <em>*</em>}</span><select value={map[f.name] ?? ''} onChange={(e) => setMap((m) => ({ ...m, [f.name]: e.target.value === '' ? '' : Number(e.target.value) }))}><option value="">— skip —</option>{rows[0].map((h, i) => <option key={i} value={i}>{h || `Column ${i + 1}`}</option>)}</select></label>)}</div>
        {busy && <div className="progress"><i style={{ width: `${prog}%` }} /></div>}</>}
      {report && <div className={`banner ${report.errs.length ? 'warn' : 'ok'}`}><Icon name={report.errs.length ? 'alert' : 'checkCircle'} size={16} />Imported {report.ok} record{report.ok === 1 ? '' : 's'}{report.errs.length ? `, ${report.errs.length} skipped` : ''}.</div>}
      {report?.errs.length > 0 && <ul className="err-list">{report.errs.slice(0, 20).map((e) => <li key={e.row}>Row {e.row}: {e.msg}</li>)}</ul>}
    </div>
    <div className="modal-foot"><button className="btn" onClick={onClose}>{report ? 'Close' : 'Cancel'}</button>{rows && !report && <button className="btn primary" disabled={busy} onClick={run}>{busy ? <><Spinner /> Importing {prog}%</> : `Import ${rows.length - 1} rows`}</button>}</div></Modal>
}

// ---------------- page ----------------
export default function EntityPage({ adapter, bp, entity, hash, go }) {
  const { toast, confirm } = useUI()
  const [q, setQ] = useState(''); const [filters, setFilters] = useState({}); const [sort, setSort] = useState(entity.sort || '-id'); const [page, setPage] = useState(1); const [size, setSize] = useState(() => store.get('page_size', 15))
  const [data, setData] = useState({ items: [], total: 0 }); const [view, setView] = useState(() => store.get(`view_${entity.key}`, entity.kanban ? 'board' : 'table'))
  const [form, setForm] = useState(null); const [openId, setOpenId] = useState(null); const [loading, setLoading] = useState(true); const [sel, setSel] = useState(new Set()); const [importing, setImporting] = useState(false)
  const [hidden, setHidden] = useState(() => new Set(store.get(`cols_${entity.key}`, []))); const [counts, setCounts] = useState({}); const [dense, setDense] = useState(() => store.get('dense', false))
  const statusField = entity.kanban ? entity.fmap[entity.kanban] : entity.fields.find((f) => f.type === 'enum')
  const pageSize = view === 'board' ? 500 : size
  const load = useCallback(async () => {
    try { const r = await adapter.list(entity.key, { q, sort, page: view === 'board' ? 1 : page, page_size: pageSize, ...filters }); setData(r) } catch (x) { toast(x.message, 'err') }
    setLoading(false)
    if (statusField) { const c = {}; await Promise.all(statusField.options.slice(0, 8).map(async (o) => { try { c[o] = (await adapter.list(entity.key, { [statusField.name]: o, page_size: 1 })).total } catch { /* ignore */ } })); setCounts(c) }
  }, [adapter, entity.key, q, sort, page, filters, view, pageSize])
  useEffect(() => { const t = setTimeout(load, q ? 220 : 0); return () => clearTimeout(t) }, [load])
  useLive(adapter, [entity.key], load)
  useEffect(() => { const m = /open=(\d+)/.exec(hash); if (m) setOpenId(Number(m[1])); if (/new=1/.test(hash)) setForm({ row: null }) }, [hash])
  useEffect(() => { setSel(new Set()) }, [page, q, filters, sort])
  const cols = entity.list.map((c) => entity.fmap[c]).filter((f) => f && !hidden.has(f.name))
  const allCols = entity.fields
  const enums = entity.fields.filter((f) => f.type === 'enum' && f !== statusField).slice(0, 2)
  const pages = Math.max(1, Math.ceil(data.total / pageSize))
  const toggleSort = (name) => setSort((s) => (s === name ? `-${name}` : name))
  const setV = (v) => { setView(v); store.set(`view_${entity.key}`, v) }
  const activeFilters = Object.values(filters).filter(Boolean).length + (q ? 1 : 0)
  const totalCount = Object.values(counts).reduce((a, b) => a + b, 0)

  const exportCSV = async (onlySelected) => {
    let rows
    if (onlySelected) rows = data.items.filter((r) => sel.has(r.id))
    else { rows = []; for (let p = 1; p < 200; p++) { const r = await adapter.list(entity.key, { q, sort, page: p, page_size: 500, ...filters }); rows.push(...r.items); if (rows.length >= r.total || !r.items.length) break } }
    const fields = entity.fields
    download(`${entity.key}-${new Date().toISOString().slice(0, 10)}.csv`, toCSV(['id', ...fields.map((f) => f.label)], rows.map((r) => [r.id, ...fields.map((f) => (f.type === 'ref' ? r._labels?.[f.name] ?? r[f.name] : r[f.name]))])))
    toast(`Exported ${rows.length} ${entity.label.toLowerCase()}`)
  }
  const bulkDelete = async () => {
    if (!(await confirm({ title: `Delete ${sel.size} ${entity.label.toLowerCase()}?`, body: 'This cannot be undone.', ok: 'Delete', danger: true }))) return
    let ok = 0, bad = 0; for (const id of sel) { try { await adapter.remove(entity.key, id); ok++ } catch { bad++ } }
    toast(bad ? `${ok} deleted, ${bad} could not be deleted (other records depend on them)` : `${ok} deleted`, bad ? 'err' : 'ok'); setSel(new Set()); load()
  }
  const duplicate = (row) => { const p = {}; for (const f of entity.fields) if (!f.computed && !f.unique) p[f.name] = row[f.name]; setOpenId(null); setForm({ row: null, preset: p }) }
  const allSel = data.items.length > 0 && data.items.every((r) => sel.has(r.id))

  return <div className="page">
    <header className="page-head"><div className="page-title"><span className="page-icon"><Icon name={entity.iconName} size={20} /></span><div><h1>{entity.label}</h1><p className="muted">{data.total.toLocaleString()} record{data.total === 1 ? '' : 's'}{activeFilters ? ' match your filters' : ''}</p></div></div>
      <div className="head-actions">
        <button className="btn" onClick={() => setImporting(true)}><Icon name="upload" size={16} /> Import</button>
        <button className="btn" onClick={() => exportCSV(false)}><Icon name="download" size={16} /> Export</button>
        <button className="btn primary" onClick={() => setForm({ row: null })}><Icon name="plus" size={16} /> New {entity.singular.toLowerCase()}</button></div></header>

    {statusField && <div className="status-strip">
      <button className={`stat-chip ${!filters[statusField.name] ? 'on' : ''}`} onClick={() => { setFilters((p) => ({ ...p, [statusField.name]: '' })); setPage(1) }}><span>All</span><b>{totalCount || data.total}</b></button>
      {statusField.options.slice(0, 8).map((o, i) => <button key={o} className={`stat-chip ${filters[statusField.name] === o ? 'on' : ''}`} style={{ '--b': `var(--c${i % 8})` }} onClick={() => { setFilters((p) => ({ ...p, [statusField.name]: p[statusField.name] === o ? '' : o })); setPage(1) }}><i /><span>{o}</span><b>{counts[o] ?? '·'}</b></button>)}</div>}

    <div className="toolbar">
      <div className="search"><Icon name="search" size={16} /><input type="search" placeholder={`Search ${entity.label.toLowerCase()}…`} value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} />{q && <button className="clear" onClick={() => setQ('')}><Icon name="x" size={14} /></button>}</div>
      {enums.map((f) => <select key={f.name} className="filter" value={filters[f.name] || ''} onChange={(e) => { setFilters((p) => ({ ...p, [f.name]: e.target.value })); setPage(1) }}><option value="">All {f.label.toLowerCase()}</option>{f.options.map((o) => <option key={o}>{o}</option>)}</select>)}
      {activeFilters > 0 && <button className="btn ghost sm" onClick={() => { setQ(''); setFilters({}); setPage(1) }}><Icon name="x" size={14} /> Clear</button>}
      <div className="spacer" />
      {view === 'table' && <Menu trigger={(t) => <button className="btn sm" onClick={t}><Icon name="columns" size={15} /> Columns</button>}>
        <div className="menu-title">Visible columns</div>{entity.list.map((c) => { const f = entity.fmap[c]; return <label key={c} className="menu-item check" onClick={(e) => e.stopPropagation()}><input type="checkbox" checked={!hidden.has(c)} disabled={c === entity.title_field} onChange={() => { const h = new Set(hidden); h.has(c) ? h.delete(c) : h.add(c); setHidden(h); store.set(`cols_${entity.key}`, [...h]) }} />{f.label}</label> })}
        <div className="menu-sep" /><label className="menu-item check" onClick={(e) => e.stopPropagation()}><input type="checkbox" checked={dense} onChange={(e) => { setDense(e.target.checked); store.set('dense', e.target.checked) }} />Compact rows</label></Menu>}
      {entity.kanban && <div className="seg"><button className={view === 'table' ? 'on' : ''} onClick={() => setV('table')} title="Table"><Icon name="table" size={15} /> Table</button><button className={view === 'board' ? 'on' : ''} onClick={() => setV('board')} title="Board"><Icon name="kanban" size={15} /> Board</button></div>}
    </div>

    {sel.size > 0 && <div className="bulk-bar"><b>{sel.size} selected</b><button className="btn sm" onClick={() => exportCSV(true)}><Icon name="download" size={14} /> Export selected</button><button className="btn sm danger" onClick={bulkDelete}><Icon name="trash" size={14} /> Delete</button><button className="btn ghost sm" onClick={() => setSel(new Set())}>Clear selection</button></div>}

    {view === 'board' && entity.kanban ? (loading ? <Skeleton rows={4} /> : <Kanban adapter={adapter} entity={entity} rows={data.items} reload={load} open={setOpenId} />) :
      <div className={`card table-card ${dense ? 'dense' : ''}`}>
        {loading ? <Skeleton rows={6} /> : data.items.length ? <div className="table-scroll"><table>
          <thead><tr><th className="cb"><input type="checkbox" aria-label="Select all" checked={allSel} onChange={() => setSel(allSel ? new Set() : new Set(data.items.map((r) => r.id)))} /></th>
            {cols.map((f) => <th key={f.name} onClick={() => toggleSort(f.name)} className={NUMERIC.includes(f.type) ? 'num' : ''} aria-sort={sort.replace('-', '') === f.name ? (sort.startsWith('-') ? 'descending' : 'ascending') : 'none'}><span>{f.label}{sort.replace('-', '') === f.name && <Icon name={sort.startsWith('-') ? 'arrowDown' : 'arrowUp'} size={12} />}</span></th>)}<th className="act" /></tr></thead>
          <tbody>{data.items.map((r) => <tr key={r.id} className={sel.has(r.id) ? 'sel' : ''} onClick={() => setOpenId(r.id)}>
            <td className="cb" onClick={(e) => e.stopPropagation()}><input type="checkbox" aria-label="Select row" checked={sel.has(r.id)} onChange={() => { const s = new Set(sel); s.has(r.id) ? s.delete(r.id) : s.add(r.id); setSel(s) }} /></td>
            {cols.map((f) => <td key={f.name} data-label={f.label} className={NUMERIC.includes(f.type) ? 'num' : ''}>{f.name === entity.title_field ? <span className="title-cell"><Avatar text={titleOf(entity, r)} size={28} /><b>{titleOf(entity, r)}</b></span> : <Cell f={f} row={r} />}</td>)}
            <td className="act" onClick={(e) => e.stopPropagation()}><Menu trigger={(t) => <button className="icon-btn sm" onClick={t} aria-label="Row actions"><Icon name="more" size={16} /></button>}>
              <button className="menu-item" onClick={() => setOpenId(r.id)}><Icon name="external" size={15} /> Open</button><button className="menu-item" onClick={() => setForm({ row: r })}><Icon name="edit" size={15} /> Edit</button><button className="menu-item" onClick={() => duplicate(r)}><Icon name="copy" size={15} /> Duplicate</button><div className="menu-sep" />
              <button className="menu-item danger" onClick={async () => { if (await confirm({ title: `Delete ${titleOf(entity, r)}?`, body: 'This cannot be undone.', ok: 'Delete', danger: true })) { try { await adapter.remove(entity.key, r.id); toast(`${entity.singular} deleted`); load() } catch (x) { toast(x.message, 'err') } } }}><Icon name="trash" size={15} /> Delete</button></Menu></td></tr>)}</tbody></table></div>
          : <Empty icon={entity.iconName} title={activeFilters ? 'No matching records' : `No ${entity.label.toLowerCase()} yet`} body={activeFilters ? 'Try a different search or clear the filters.' : `Create your first ${entity.singular.toLowerCase()} or import a CSV.`} action={activeFilters ? <button className="btn" onClick={() => { setQ(''); setFilters({}) }}>Clear filters</button> : <button className="btn primary" onClick={() => setForm({ row: null })}><Icon name="plus" size={16} /> New {entity.singular.toLowerCase()}</button>} />}
        {data.total > 0 && <div className="pager"><span className="muted">Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, data.total)} of {data.total.toLocaleString()}</span><div className="spacer" />
          <select className="filter sm" value={size} onChange={(e) => { setSize(Number(e.target.value)); store.set('page_size', Number(e.target.value)); setPage(1) }}>{[10, 15, 25, 50, 100].map((n) => <option key={n} value={n}>{n} / page</option>)}</select>
          <button className="icon-btn sm" disabled={page <= 1} onClick={() => setPage(page - 1)} aria-label="Previous"><Icon name="chevronLeft" size={16} /></button><span className="page-no">{page} / {pages}</span><button className="icon-btn sm" disabled={page >= pages} onClick={() => setPage(page + 1)} aria-label="Next"><Icon name="chevronRight" size={16} /></button></div>}
      </div>}

    {form && <RecordForm adapter={adapter} entity={entity} row={form.row} preset={form.preset} onClose={() => { setForm(null); if (/new=1/.test(location.hash)) history.replaceState(null, '', `#/e/${entity.key}`) }} onSaved={(s) => { setForm(null); load(); setOpenId(s.id) }} />}
    {openId && <RecordDrawer adapter={adapter} bp={bp} entity={entity} id={openId} go={go} onClose={() => { setOpenId(null); if (/open=/.test(location.hash)) history.replaceState(null, '', `#/e/${entity.key}`) }} onEdit={(row) => { setOpenId(null); setForm({ row }) }} onDuplicate={duplicate} onDeleted={() => { setOpenId(null); load() }} />}
    {importing && <ImportDialog adapter={adapter} entity={entity} onClose={() => setImporting(false)} onDone={load} />}
  </div>
}
