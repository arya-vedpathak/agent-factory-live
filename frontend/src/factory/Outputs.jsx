import { useCallback, useEffect, useMemo, useState } from 'react'
import { BarChart3, BookOpen, CheckCircle2, Cpu, Database, Download, ExternalLink, FileCheck2, FolderKanban, HeartPulse, History, LoaderCircle, LogOut, Monitor, Pencil, Play, RefreshCw, Search, Server, Settings as Cog, ShieldCheck, Sparkles, Users, Wand2, XCircle } from 'lucide-react'
import { AreaChart, Avatar, BarList, Card, Donut, Empty, PageHead, Pill, PALETTE } from './ui'
import { API, ago, download, fmtDate, previewUrl, req, saveFile, toCSV } from './api'
import { ProjectMenu } from './Overview'

// ---------------- Deliverables ----------------
export function DeliverablesPage({ data, go, onRun, onEdit }) {
  const items = (data?.recent || []).filter((p) => p.on_disk)
  return <div className="fx-page">
    <PageHead icon={FileCheck2} title="Deliverables" sub="Every project that is ready to hand over: download the ZIP, run it, preview it or keep refining it." />
    {items.length ? <div className="fx-deliv">{items.map((p) => <Card key={p.history_id} className="fx-deliv-card">
      <div className="fx-deliv-top"><span className={`fx-proj-ic fx-proj-ic--${p.kind} lg`}>{p.kind === 'studio' ? <Sparkles size={18} /> : <FolderKanban size={18} />}</span><div><h3>{p.name}</h3><small className="fx-muted">{p.created_by} · {ago(p.updated_at)}</small></div><Pill>{p.status}</Pill></div>
      <div className="fx-deliv-meta"><span>{p.kind === 'studio' ? `Version ${p.version}` : 'Starter template'}</span><span>{p.backend === 'express' ? 'Node · Express' : p.backend === 'fastapi' ? 'Python · FastAPI' : 'Python script'}</span><span>{p.platform || 'web'}</span><span>Checks {p.checks}</span></div>
      <p className="fx-p fx-clamp">{p.prompt}</p>
      <div className="fx-row fx-wrap"><button className="fx-btn fx-btn--primary sm" onClick={() => download(p.project_id)}><Download size={14} /> ZIP</button><button className="fx-btn sm" onClick={() => onRun(p)}><Play size={14} /> Run</button>
        {p.kind === 'studio' && <a className="fx-btn sm" href={previewUrl(p.history_id)} target="_blank" rel="noreferrer"><Monitor size={14} /> Preview</a>}
        {p.kind === 'studio' ? <button className="fx-btn sm" onClick={() => go('studio', { open: p.history_id })}><Wand2 size={14} /> Refine</button> : <button className="fx-btn sm" onClick={() => onEdit(p)}><Pencil size={14} /> Edit</button>}</div>
    </Card>)}</div> : <Card><Empty icon={FileCheck2} title={data ? 'No deliverables yet' : 'Loading…'} body="Generate a project in Studio or Initiatives." /></Card>}
  </div>
}

// ---------------- Project Library ----------------
export function LibraryPage({ data, go, onRun, onEdit, onDelete }) {
  const [q, setQ] = useState(''); const [kind, setKind] = useState(''); const [who, setWho] = useState(''); const [status, setStatus] = useState(''); const [sort, setSort] = useState('updated')
  const all = data?.recent || []
  const people = [...new Set(all.map((p) => p.created_by))]
  const list = all.filter((p) => (!q || `${p.name} ${p.prompt}`.toLowerCase().includes(q.toLowerCase())) && (!kind || p.kind === kind) && (!who || p.created_by === who) && (!status || p.status === status))
    .sort((a, b) => (sort === 'name' ? a.name.localeCompare(b.name) : (b.updated_at || '').localeCompare(a.updated_at || '')))
  return <div className="fx-page">
    <PageHead icon={FolderKanban} title="Project Library" sub={`${all.length} project${all.length === 1 ? '' : 's'} built by the team.`}>
      <button className="fx-btn" onClick={() => saveFile('project-library.csv', toCSV(['Name', 'Type', 'Creator', 'Status', 'Stage', 'Version', 'Backend', 'Updated'], list.map((p) => [p.name, p.kind, p.created_by, p.status, p.stage, p.version, p.backend, p.updated_at])))}><Download size={15} /> Export</button>
      <button className="fx-btn fx-btn--primary" onClick={() => go('studio', { fresh: Date.now() })}><Sparkles size={15} /> New project</button></PageHead>
    <Card pad={false}>
      <div className="fx-toolbar"><div className="fx-search"><Search size={15} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search projects…" /></div>
        <select className="fx-select" value={kind} onChange={(e) => setKind(e.target.value)}><option value="">All types</option><option value="studio">Studio apps</option><option value="initiative">Starter templates</option></select>
        <select className="fx-select" value={who} onChange={(e) => setWho(e.target.value)}><option value="">All creators</option>{people.map((p) => <option key={p}>{p}</option>)}</select>
        <select className="fx-select" value={status} onChange={(e) => setStatus(e.target.value)}><option value="">Any status</option><option>Validated</option><option>Running</option><option>Needs review</option></select>
        <span className="fx-spacer" /><select className="fx-select" value={sort} onChange={(e) => setSort(e.target.value)}><option value="updated">Recently updated</option><option value="name">Name A–Z</option></select></div>
      {list.length ? <div className="fx-table-wrap"><table className="fx-table"><thead><tr><th>Project</th><th>Creator</th><th>Stack</th><th>Stage</th><th>Checks</th><th>Status</th><th>Updated</th><th /></tr></thead>
        <tbody>{list.map((p) => <tr key={p.history_id}>
          <td><button className="fx-proj" onClick={() => go(p.kind === 'studio' ? 'studio' : 'initiatives', { open: p.history_id })}><span className={`fx-proj-ic fx-proj-ic--${p.kind}`}>{p.kind === 'studio' ? <Sparkles size={13} /> : <FolderKanban size={13} />}</span><span><b>{p.name}</b><small>{p.kind === 'studio' ? `Studio app · v${p.version}` : 'Starter template'}</small></span></button></td>
          <td><span className="fx-who"><Avatar name={p.created_by} size={24} />{p.created_by}</span></td><td>{p.backend === 'express' ? 'Node · Express' : p.backend === 'fastapi' ? 'Python · FastAPI' : 'Python'}</td><td>{p.stage}</td><td>{p.checks}</td><td><Pill>{p.status}</Pill></td><td className="fx-muted fx-nowrap">{ago(p.updated_at)}</td>
          <td className="fx-right"><ProjectMenu p={p} go={go} onRun={onRun} onEdit={onEdit} onDelete={onDelete} /></td></tr>)}</tbody></table></div>
        : <Empty icon={FolderKanban} title={all.length ? 'No matching projects' : 'No projects yet'} />}
    </Card>
  </div>
}

// ---------------- Documentation ----------------
const DOCS = [
  ['Getting started', 'start', [['Start the backend', 'Run start-backend (Windows: start-backend.bat). Do not use --reload: building writes files and would restart the server.'], ['Start the factory UI', 'Run start-frontend and open http://localhost:5173. Everyone on the team creates their own account.'], ['AI engine', 'Set UNSLOTH_API_KEY, UNSLOTH_BASE_URL and UNSLOTH_MODEL in backend/.env. Without it every build still works from tested blueprints.']]],
  ['Building software', 'studio', [['Overview → Start Building', 'Describe the idea, give it a name, pick a project type. Full-stack types open Studio and build immediately; Starter Template runs the classic pipeline.'], ['Studio', 'Live preview as you type, options (target, backend, currency, colour), design, context memory. Generate writes the full project; Refine makes a new version from a plain-English change.'], ['Project types', 'Full-Stack SaaS and Web Application build a responsive web app + API. Mobile and Desktop produce an installable PWA. Python/Node force the backend.']]],
  ['Design & reference images', 'design', [['Styles', 'Auto gives each project its own look. Or choose Classic, Midnight, Aurora, Paper, Vivid or Neon.'], ['Reference image', 'Drop, choose or paste a screenshot. The factory measures page background, card colour, text colour, accent and palette, dark/light and menu position, and builds the app in that look. It does not copy fonts, icons or exact layouts.'], ['Theme consistency', 'Every button, input, table, badge, chart and the login page of a generated app reads the same theme, so the whole app matches.']]],
  ['What every generated app includes', 'apps', [['Modules', 'Table with search, status chips, filters, sorting, column chooser, bulk actions, CSV import/export; kanban board where a status exists; slide-over forms with validation; record detail with related records and activity.'], ['Dashboard', 'KPIs, trend and distribution charts, recent records and a live activity feed.'], ['Web scraper', 'Pull titles, SEO tags, links, tables, emails, phones, images, JSON-LD and custom CSS-selector fields from public pages; crawl up to 25 pages; export CSV/JSON or import scraped tables into any module. Respects robots.txt and refuses private networks.'], ['Platform', 'JWT login, SQLite → PostgreSQL, real-time updates, installable PWA, Docker, docker-compose, GitHub Actions CI, tests and README.']]],
  ['Run, verify & deliver', 'run', [['Run & verify', 'Starts the project on this machine (ports 9100–9199) and checks health, login, every module, dashboard and create → read → delete.'], ['Deliverables', 'Download the ZIP. Deploy with Docker on any host (Render, Railway, Fly.io, a VPS); set DATABASE_URL, SECRET_KEY and ADMIN_* first.'], ['Edit files', 'Edit any file by hand or ask the AI for reviewed changes; originals are backed up.']]],
  ['Team', 'team', [['Accounts', 'Each member signs up on the login screen. Everyone sees everyone’s projects and activity.'], ['Scope switch', 'The Workspace switch in the top bar shows the whole team or only your own work.'], ['Activity', 'Agent Activity and Execution History show who generated, refined, ran, verified, downloaded or deleted what.']]],
]
export function DocsPage() {
  const [q, setQ] = useState('')
  const docs = DOCS.map(([t, id, items]) => [t, id, items.filter(([h, b]) => !q || `${t} ${h} ${b}`.toLowerCase().includes(q.toLowerCase()))]).filter(([, , i]) => i.length)
  return <div className="fx-page">
    <PageHead icon={BookOpen} title="Documentation" sub="How to use the factory and what it produces."><a className="fx-btn" href={`${API}/docs`} target="_blank" rel="noreferrer"><ExternalLink size={15} /> API reference</a></PageHead>
    <div className="fx-docs"><aside className="fx-card"><div className="fx-search"><Search size={15} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search docs…" /></div><nav>{docs.map(([t, id]) => <a key={id} href={`#doc-${id}`} onClick={(e) => { e.preventDefault(); document.getElementById(`doc-${id}`)?.scrollIntoView({ behavior: 'smooth' }) }}>{t}</a>)}</nav></aside>
      <div className="fx-col">{docs.map(([t, id, items]) => <Card key={id} title={t}><div id={`doc-${id}`} className="fx-doc">{items.map(([h, b]) => <div key={h}><h4>{h}</h4><p>{b}</p></div>)}</div></Card>)}{!docs.length && <Card><Empty icon={BookOpen} title="Nothing matches your search" /></Card>}</div></div>
  </div>
}

// ---------------- Analytics ----------------
export function AnalyticsPage({ data }) {
  const t = data?.totals || {}; const b = data?.breakdown || { domains: [], backends: [], platforms: [], members: [] }
  const labels = (data?.series?.days || []).map((d) => new Date(d + 'T00:00').toLocaleDateString(undefined, { day: '2-digit', month: 'short' }))
  const domainName = (k) => k.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
  return <div className="fx-page">
    <PageHead icon={BarChart3} title="Analytics" sub="What the factory has produced and how reliably." />
    <div className="fx-kpis">
      {[['Projects', t.projects], ['Studio apps', t.studio], ['Starter templates', t.initiatives], ['Versions built', t.versions], ['Build success', t.projects ? `${t.success_rate}%` : '—'], ['Team members', t.members]].map(([l, v]) => <div className="fx-kpi" key={l}><span>{l}</span><div><b>{v ?? '—'}</b></div></div>)}
    </div>
    <Card title="Activity over 14 days" action={<div className="fx-legend"><span><i style={{ background: '#22b8cf' }} />Builds</span><span><i style={{ background: '#7356f9' }} />Refinements</span><span><i style={{ background: '#34d399' }} />Runs</span><span><i style={{ background: '#f59e0b' }} />Downloads</span></div>}>
      {data ? <AreaChart labels={labels} series={[{ name: 'Builds', color: '#22b8cf', values: data.series.generated }, { name: 'Refinements', color: '#7356f9', values: data.series.refined }, { name: 'Runs', color: '#34d399', values: data.series.runs }, { name: 'Downloads', color: '#f59e0b', values: data.series.downloads }]} height={240} /> : <div className="fx-skel" />}
    </Card>
    <div className="fx-grid3">
      <Card title="By technology"><Donut items={b.backends} colors={PALETTE} /></Card>
      <Card title="By business domain"><BarList items={b.domains.map(([k, v]) => [domainName(k), v])} color={PALETTE} empty="Domains appear after Studio builds" /></Card>
      <Card title="By team member"><BarList items={b.members} color="#7356f9" /></Card>
    </div>
    <Card title="By target platform"><BarList items={b.platforms} color="#22b8cf" empty="Platforms appear after Studio builds" /></Card>
  </div>
}

// ---------------- Execution History ----------------
const EXEC = ['generated', 'refined', 'edited', 'ran', 'verified', 'downloaded', 'deleted']
export function HistoryPage({ toast, go, mineId = '' }) {
  const [items, setItems] = useState([]); const [act, setAct] = useState(''); const [q, setQ] = useState(''); const [loading, setLoading] = useState(true)
  useEffect(() => { req('/api/team/activity?limit=500').then((d) => setItems(d.activity.filter((i) => EXEC.includes(i.action)))).catch((e) => toast(e.message, 'err')).finally(() => setLoading(false)) }, [])
  const list = items.filter((i) => (!mineId || String(i.user_id) === String(mineId)) && (!act || i.action === act) && (!q || `${i.project_name} ${i.detail} ${i.user_name}`.toLowerCase().includes(q.toLowerCase())))
  return <div className="fx-page">
    <PageHead icon={History} title="Execution History" sub="Every build, refinement, edit, run, verification, download and deletion.">
      <button className="fx-btn" onClick={() => saveFile('execution-history.csv', toCSV(['When', 'Action', 'Project', 'Member', 'Detail'], list.map((i) => [i.created_at, i.action, i.project_name, i.user_name, i.detail])))}><Download size={15} /> Export CSV</button></PageHead>
    <Card pad={false}>
      <div className="fx-toolbar"><div className="fx-search"><Search size={15} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search project, member or prompt…" /></div>
        <div className="fx-chips"><button className={!act ? 'on' : ''} onClick={() => setAct('')}>All <b>{items.length}</b></button>{EXEC.map((a) => { const n = items.filter((i) => i.action === a).length; return n ? <button key={a} className={act === a ? 'on' : ''} onClick={() => setAct(a)}>{a} <b>{n}</b></button> : null })}</div></div>
      {loading ? <div className="fx-skel m" /> : list.length ? <div className="fx-table-wrap"><table className="fx-table"><thead><tr><th>When</th><th>Action</th><th>Project</th><th>Member</th><th>Detail</th></tr></thead>
        <tbody>{list.map((i) => <tr key={i.id}><td className="fx-nowrap">{fmtDate(i.created_at)}</td><td><Pill tone={i.action === 'deleted' ? 'bad' : i.action === 'generated' ? 'run' : i.action === 'verified' ? 'ok' : 'idle'}>{i.action}</Pill></td><td><b>{i.project_name || i.project_id || '—'}</b></td><td><span className="fx-who"><Avatar name={i.user_name} size={22} />{i.user_name}</span></td><td className="fx-muted fx-detail">{i.detail}</td></tr>)}</tbody></table></div>
        : <Empty icon={History} title="No executions recorded yet" body="Executions are recorded for signed-in team members." />}
    </Card>
  </div>
}

// ---------------- System Health ----------------
export function HealthPage({ data, refresh }) {
  const [ping, setPing] = useState(null); const [llm, setLlm] = useState(null); const [testing, setTesting] = useState(false)
  const check = useCallback(async () => { const t0 = performance.now(); try { const h = await req('/api/health'); setPing({ ok: h.status === 'ok', ms: Math.round(performance.now() - t0) }) } catch { setPing({ ok: false }) } }, [])
  useEffect(() => { check() }, [check])
  const testAi = async () => { setTesting(true); try { setLlm(await req('/api/studio/llm-check')) } catch (e) { setLlm({ error: e.message }) } finally { setTesting(false) } }
  const ai = llm || data?.ai || {}; const sys = data?.system || {}
  const rows = [
    ['Factory API', Server, ping ? (ping.ok ? 'ok' : 'bad') : 'wait', ping ? (ping.ok ? `Responding · ${ping.ms} ms` : 'Not responding') : 'Checking…'],
    [`AI engine (${ai.provider || 'Unsloth Studio'})`, Cpu, ai.reachable === true ? 'ok' : ai.reachable === false ? 'bad' : ai.configured ? 'warn' : 'bad', ai.reachable === true ? `Connected · ${ai.model}` : ai.reachable === false ? (ai.error || 'Unreachable') : ai.configured ? 'Configured · press Test AI' : 'No API key: add one in Agent Monitoring → Engine settings'],
    ['Generated-app UI engine', Monitor, sys.engine_built ? 'ok' : 'bad', sys.engine_built ? 'Built and ready' : 'Missing: run npm run build in backend/studio/engine'],
    ['Team sign-in', ShieldCheck, sys.auth ? 'ok' : 'warn', sys.auth ? 'Required for every API call' : 'Disabled (TEAM_AUTH=off)'],
    ['Database', Database, data ? 'ok' : 'wait', data ? `${sys.db_path} · ${data.totals.projects} projects · ${sys.outputs} project folders` : '…'],
    ...(sys.live ? [] : [['Node.js (for Express apps)', Server, sys.node ? 'ok' : 'warn', sys.node ? 'Installed' : 'Not found: Express projects cannot be run here']]),
    ['Running apps', Play, 'ok', `${data?.totals?.running_apps ?? 0} running · ${data?.totals?.active_builds ?? 0} builds in progress`],
  ]
  const bad = rows.filter((r) => r[2] === 'bad').length
  return <div className="fx-page">
    <PageHead icon={HeartPulse} title="System Health" sub={bad ? `${bad} component${bad > 1 ? 's' : ''} need attention` : 'All core components operational'}><button className="fx-btn" onClick={testAi} disabled={testing}>{testing ? <LoaderCircle size={15} className="fx-spin" /> : <Cpu size={15} />} Test AI</button><button className="fx-btn" onClick={() => { check(); refresh() }}><RefreshCw size={15} /> Re-check</button></PageHead>
    <Card pad={false}><ul className="fx-health">{rows.map(([l, I, s, d]) => <li key={l}><span className={`fx-h-ic fx-h-ic--${s}`}><I size={17} /></span><div><b>{l}</b><small>{d}</small></div>{s === 'ok' ? <CheckCircle2 size={18} className="fx-ok" /> : s === 'wait' ? <LoaderCircle size={18} className="fx-spin fx-muted" /> : <XCircle size={18} className={s === 'bad' ? 'fx-bad' : 'fx-warn'} />}</li>)}</ul></Card>
    <Card title="Versions"><dl className="fx-dl fx-dl--3"><div><dt>Studio</dt><dd>{sys.studio_version || '—'}</dd></div><div><dt>Python</dt><dd>{sys.python || '—'}</dd></div><div><dt>Updated</dt><dd>{ago(data?.generated_at)}</dd></div></dl></Card>
  </div>
}

// ---------------- Settings ----------------
export function SettingsPage({ user, data, logout, toast }) {
  const [members, setMembers] = useState([]); const [facts, setFacts] = useState([])
  const load = () => Promise.all([req('/api/team/members').then((d) => setMembers(d.members)).catch(() => {}), req('/api/studio/memory').then((d) => setFacts(d.facts)).catch(() => {})])
  useEffect(() => { load() }, [])
  const pin = async (text) => { try { await req('/api/studio/memory/facts', { method: 'POST', body: { text, scope: 'global' } }); toast(`Default saved: ${text}`); load() } catch (e) { toast(e.message, 'err') } }
  const ai = data?.ai || {}
  return <div className="fx-page fx-page--narrow">
    <PageHead icon={Cog} title="Settings" sub="Your account, team, build defaults and AI engine." />
    <Card title="Your account"><div className="fx-acct"><Avatar name={user?.name} size={52} /><div><b>{user?.name}</b><span className="fx-muted">{user?.email}</span><small className="fx-muted">Member since {user?.created_at ? new Date(user.created_at).toLocaleDateString() : '—'}</small></div><span className="fx-spacer" /><button className="fx-btn fx-btn--danger" onClick={logout}><LogOut size={15} /> Log out</button></div></Card>
    <Card title="Team" sub={`${members.length} member${members.length === 1 ? '' : 's'} · teammates join by creating an account on the sign-in screen`}>
      <ul className="fx-members">{members.map((m) => <li key={m.id}><Avatar name={m.name} size={34} /><div><b>{m.name}{m.id === user?.id && <em> you</em>}</b><small>{m.email}</small></div><span className="fx-muted fx-small">{m.projects} projects · active {ago(m.last_active)}</span></li>)}</ul>
    </Card>
    <Card title="Build defaults" sub="Pinned as preferences; applied to every new build unless a project overrides them.">
      <div className="fx-defaults">
        <label>Currency<select className="fx-select" defaultValue="" onChange={(e) => e.target.value && pin(`Always use ${e.target.value}`)}><option value="">Choose…</option>{['INR', 'USD', 'EUR', 'GBP', 'AED'].map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>Backend<select className="fx-select" defaultValue="" onChange={(e) => e.target.value && pin(`Prefer ${e.target.value} backend`)}><option value="">Choose…</option><option value="Python">Python · FastAPI</option><option value="Node">Node · Express</option></select></label>
        <label>Brand colour<input type="color" className="fx-color" defaultValue="#7356f9" onBlur={(e) => pin(`Brand colour ${e.target.value}`)} /></label>
      </div>
      {facts.length > 0 && <div className="fx-tags fx-mt">{facts.map((f) => <span key={f.id}>{f.text}</span>)}</div>}
    </Card>
    <Card title="AI engine" sub="Configured in backend/.env (the key is never shown or sent to the browser)">
      <dl className="fx-dl fx-dl--2"><div><dt>Provider</dt><dd>{ai.provider || 'Unsloth'}</dd></div><div><dt>Model</dt><dd>{ai.model || '—'}</dd></div><div><dt>Server</dt><dd className="fx-mono">{ai.base_url || '—'}</dd></div><div><dt>API key</dt><dd>{ai.configured ? 'Set' : 'Missing'}</dd></div></dl>
    </Card>
  </div>
}
