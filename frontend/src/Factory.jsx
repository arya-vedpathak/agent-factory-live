import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Activity, BarChart3, Bell, BookOpen, Bot, Box, ChevronDown, ChevronRight, Database, FileCheck2, FolderKanban, HeartPulse, History, LayoutGrid, ListChecks, LogOut, Menu, MonitorDot, PlayCircle, Search, Settings, Sparkles, Users, Workflow, X } from 'lucide-react'
import StudioPanel from './Studio.jsx'
import { RunModal } from './Run.jsx'
import { API, ago, req } from './factory/api'
import { Avatar, Popover, ToastProvider, useToast } from './factory/ui'
import Overview from './factory/Overview'
import Initiatives from './factory/Initiatives'
import Editor from './factory/Editor'
import { ActivityPage, MemoryPage, MonitoringPage, RegistryPage, WorkflowPage } from './factory/Ecosystem'
import { AnalyticsPage, DeliverablesPage, DocsPage, HealthPage, HistoryPage, LibraryPage, SettingsPage } from './factory/Outputs'
import './factory/factory.css'

const NAV = [
  ['Workspace', [['overview', 'Overview', LayoutGrid], ['studio', 'Studio', Box], ['initiatives', 'Initiatives', ListChecks], ['memory', 'Memory Context', Database]]],
  ['AI Ecosystem', [['registry', 'Agent Registry', Bot], ['monitoring', 'Agent Monitoring', MonitorDot], ['workflow', 'Workflow Orchestration', Workflow], ['activity', 'Agent Activity', Activity]]],
  ['Outputs', [['deliverables', 'Deliverables', FileCheck2], ['library', 'Project Library', FolderKanban], ['docs', 'Documentation', BookOpen]]],
  ['Insights', [['analytics', 'Analytics', BarChart3], ['history', 'Execution History', History], ['health', 'System Health', HeartPulse]]],
]
const PAGES = Object.fromEntries(NAV.flatMap(([, items]) => items.map(([k, l, I]) => [k, { label: l, icon: I }])).concat([['settings', { label: 'Settings', icon: Settings }]]))
const greet = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening' }
const pageFromHash = () => { const k = (location.hash || '').replace(/^#\/?/, '').split('?')[0]; return PAGES[k] ? k : 'overview' }
const LAST_SEEN = 'factory-notifications-seen'

function Shell({ user, logout }) {
  const toast = useToast()
  const [page, setPage] = useState(pageFromHash); const [params, setParams] = useState({}); const [data, setData] = useState(null); const [mine, setMineRaw] = useState(() => { try { return localStorage.getItem('factory-scope') === 'mine' } catch { return false } })
  const setMine = (v) => { setMineRaw(v); try { localStorage.setItem('factory-scope', v ? 'mine' : 'team') } catch { /* ignore */ } }
  const [navOpen, setNavOpen] = useState(false); const [runTarget, setRunTarget] = useState(null); const [editTarget, setEditTarget] = useState(null)
  const [q, setQ] = useState(''); const [searchOpen, setSearchOpen] = useState(false); const [notes, setNotes] = useState([]); const [seen, setSeen] = useState(() => { try { return localStorage.getItem(LAST_SEEN) || '' } catch { return '' } })
  const [online, setOnline] = useState(true); const searchRef = useRef(null)

  const refresh = useCallback(async () => {
    try { setData(await req(`/api/studio/overview${mine ? '?mine=1' : ''}`)); setOnline(true) } catch { setOnline(false) }
    try { setNotes((await req('/api/team/activity?limit=25')).activity) } catch { /* ignore */ }
  }, [mine])
  useEffect(() => { refresh(); const t = setInterval(refresh, (data?.active_builds?.length ? 2500 : 9000)); return () => clearInterval(t) }, [refresh, data?.active_builds?.length])
  useEffect(() => { const f = () => setPage(pageFromHash()); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  useEffect(() => { const f = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); searchRef.current?.focus() } }; addEventListener('keydown', f); return () => removeEventListener('keydown', f) }, [])

  const go = useCallback((p, prm = {}) => { setParams(prm); setPage(p); setNavOpen(false); setSearchOpen(false); setQ(''); if (location.hash !== `#/${p}`) history.pushState(null, '', `#/${p}`); document.querySelector('.fx-main')?.scrollTo({ top: 0 }) }, [])
  const onDelete = useCallback(async (p) => {
    if (!window.confirm(`Remove “${p.name}” from project history? Generated files stay on disk.`)) return false
    try { await req(`/api/memory/${encodeURIComponent(p.history_id)}`, { method: 'DELETE' }); toast('Removed from history'); refresh(); return true } catch (e) { toast(e.message, 'err'); return false }
  }, [refresh])
  const onRun = (p) => setRunTarget({ id: p.project_id, name: p.name })
  const onEdit = (p) => setEditTarget(p)

  const unread = notes.filter((n) => n.created_at > seen && n.user_id !== user.id).length
  const markSeen = () => { const v = notes[0]?.created_at || new Date().toISOString(); setSeen(v); try { localStorage.setItem(LAST_SEEN, v) } catch { /* ignore */ } }
  const running = (data?.runs || []).filter((r) => ['installing', 'starting', 'running'].includes(r.status))
  const results = useMemo(() => {
    const s = q.trim().toLowerCase(); if (!s) return []
    const pages = Object.entries(PAGES).filter(([, v]) => v.label.toLowerCase().includes(s)).map(([k, v]) => ({ kind: 'Page', label: v.label, icon: v.icon, run: () => go(k) }))
    const projects = (data?.recent || []).filter((p) => `${p.name} ${p.prompt} ${p.created_by}`.toLowerCase().includes(s)).slice(0, 6).map((p) => ({ kind: p.kind === 'studio' ? 'Studio app' : 'Starter', label: p.name, sub: p.created_by, icon: p.kind === 'studio' ? Sparkles : FolderKanban, run: () => go(p.kind === 'studio' ? 'studio' : 'initiatives', { open: p.history_id }) }))
    const acts = notes.filter((n) => `${n.project_name} ${n.detail}`.toLowerCase().includes(s)).slice(0, 3).map((n) => ({ kind: 'Activity', label: `${n.user_name} ${n.action} ${n.project_name || ''}`, sub: ago(n.created_at), icon: Activity, run: () => go('activity') }))
    return [...projects, ...pages, ...acts].slice(0, 10)
  }, [q, data, notes])
  const I = PAGES[page].icon
  const builds = data?.totals?.projects

  return <div className="fx-shell">
    <aside className={`fx-side ${navOpen ? 'open' : ''}`}>
      <div className="fx-logo"><img src="/parivestra-logo.png" alt="" /><span>parivestra</span><button className="fx-icon-btn fx-side-close" onClick={() => setNavOpen(false)} aria-label="Close menu"><X size={18} /></button></div>
      <nav className="fx-nav">{NAV.map(([sec, items]) => <div key={sec}><div className="fx-nav-sec">{sec}</div>{items.map(([k, l, Ic]) => <a key={k} href={`#/${k}`} className={`fx-nav-item ${page === k ? 'on' : ''}`} onClick={(e) => { e.preventDefault(); go(k) }}><Ic size={17} /><span>{l}</span>
        {k === 'overview' && builds != null && <em className="fx-badge">{data?.totals?.active_builds ? 'LIVE' : `${builds} projects`}</em>}
        {k === 'monitoring' && running.length > 0 && <em className="fx-badge fx-badge--ok">{running.length} up</em>}</a>)}</div>)}</nav>
      <div className="fx-side-foot">
        <button className="fx-me" onClick={() => go('settings')}><Avatar name={user.name} size={32} /><span><b>{user.name}</b><small>{user.email}</small></span></button>
        <a href="#/settings" className={`fx-nav-item ${page === 'settings' ? 'on' : ''}`} onClick={(e) => { e.preventDefault(); go('settings') }}><Settings size={17} /><span>Settings</span></a>
        <button className={`fx-status ${online ? '' : 'off'}`} onClick={() => go('health')}><i />{online ? 'System Operational' : 'Backend unreachable'}</button>
      </div>
    </aside>
    {navOpen && <div className="fx-scrim" onClick={() => setNavOpen(false)} />}

    <div className="fx-body">
      <header className="fx-top">
        <button className="fx-icon-btn fx-burger" onClick={() => setNavOpen(true)} aria-label="Open menu"><Menu size={20} /></button>
        {page === 'overview' ? <h2 className="fx-greet">{greet()}, {user.name.split(' ')[0]}</h2>
          : <h2 className="fx-crumb">{(NAV.find(([, items]) => items.some(([k]) => k === page)) || ['Account'])[0]}<ChevronRight size={15} /><b>{PAGES[page].label}</b></h2>}
        <div className="fx-top-r">
          <span className="fx-ws-l">Workspace</span>
          <Popover width={250} trigger={(t) => <button className="fx-ws" onClick={t}>{mine ? 'My work' : 'Team workspace'} <ChevronDown size={15} /></button>}>
            <button data-close className={`fx-menu-item ${!mine ? 'on' : ''}`} onClick={() => { setMine(false); toast('Showing the whole team’s work') }}><Users size={15} /><span><b>Team workspace</b><small>Everyone’s projects and activity</small></span></button>
            <button data-close className={`fx-menu-item ${mine ? 'on' : ''}`} onClick={() => { setMine(true); toast('Showing only your work') }}><Avatar name={user.name} size={18} /><span><b>My work</b><small>Only what you built</small></span></button>
          </Popover>
          <div className="fx-gsearch"><Search size={16} /><input ref={searchRef} value={q} onChange={(e) => { setQ(e.target.value); setSearchOpen(true) }} onFocus={() => setSearchOpen(true)} onBlur={() => setTimeout(() => setSearchOpen(false), 160)} onKeyDown={(e) => { if (e.key === 'Enter' && results[0]) results[0].run(); if (e.key === 'Escape') { setQ(''); e.target.blur() } }} placeholder="Global Search" aria-label="Global search" /><kbd>Ctrl K</kbd>
            {searchOpen && q && <div className="fx-gresults">{results.length ? results.map((r, i) => <button key={i} onMouseDown={(e) => { e.preventDefault(); r.run() }}><r.icon size={15} /><span><b>{r.label}</b>{r.sub && <small>{r.sub}</small>}</span><em>{r.kind}</em></button>) : <p>No results for “{q}”</p>}</div>}</div>
          <Popover width={360} trigger={(t, open) => <button className="fx-icon-btn fx-bell" onClick={() => { t(); if (!open) markSeen() }} aria-label="Notifications"><Bell size={18} />{unread > 0 && <i />}</button>}>
            <div className="fx-pop-title">Notifications</div>
            <ul className="fx-notes">{notes.slice(0, 8).map((n) => <li key={n.id}><Avatar name={n.user_name} size={28} /><div><p><b>{n.user_name}</b> {n.action} {n.project_name && <b>{n.project_name}</b>}</p><small>{ago(n.created_at)}</small></div></li>)}{!notes.length && <li className="fx-muted">No activity yet.</li>}</ul>
            <button data-close className="fx-pop-foot" onClick={() => go('activity')}>View all activity</button>
          </Popover>
          <Popover width={330} trigger={(t) => <button className="fx-icon-btn fx-bell" onClick={t} aria-label="Running apps" title="Running apps"><PlayCircle size={18} />{running.length > 0 && <i className="ok" />}</button>}>
            <div className="fx-pop-title">Running apps</div>
            {running.length ? <ul className="fx-notes">{running.map((r) => <li key={r.project_id}><PlayCircle size={18} className="fx-ok" /><div><p><b>{r.project_id}</b></p><small>{r.status}{r.url ? ` · ${r.url}` : ''}</small></div><button data-close className="fx-btn sm" onClick={() => setRunTarget({ id: r.project_id, name: r.project_id })}>Open</button></li>)}</ul> : <p className="fx-pop-empty">No generated app is running. Use Run &amp; verify on a project.</p>}
            <button data-close className="fx-pop-foot" onClick={() => go('monitoring')}>Agent monitoring</button>
          </Popover>
          <Popover width={240} trigger={(t) => <button className="fx-avatar-btn" onClick={t} aria-label="Account"><Avatar name={user.name} size={34} /><i /></button>}>
            <div className="fx-pop-user"><b>{user.name}</b><small>{user.email}</small></div>
            <button data-close className="fx-menu-item" onClick={() => go('settings')}><Settings size={15} /> Settings</button>
            <button data-close className="fx-menu-item" onClick={() => go('activity')}><Activity size={15} /> Team activity</button>
            <div className="fx-menu-sep" /><button data-close className="fx-menu-item danger" onClick={logout}><LogOut size={15} /> Log out</button>
          </Popover>
        </div>
      </header>

      <main className="fx-main">
        {!['studio', 'settings', 'docs', 'registry', 'workflow', 'health'].includes(page) && data && <div className={`fx-scope ${mine ? 'fx-scope--mine' : ''}`}>
          {mine ? <Avatar name={user.name} size={18} /> : <Users size={16} />}
          <span>{mine ? <><b>My work</b> · only the {data.totals?.projects || 0} project{data.totals?.projects === 1 ? '' : 's'} and activity you created</> : <><b>Team workspace</b> · {data.totals?.projects || 0} project{data.totals?.projects === 1 ? '' : 's'} from {data.totals?.members || 1} member{data.totals?.members === 1 ? '' : 's'}</>}</span>
          <button className="fx-link" onClick={() => { setMine(!mine); toast(mine ? 'Showing the whole team’s work' : 'Showing only your work') }}>{mine ? 'Show team' : 'Show only mine'}</button>
        </div>}
        {page === 'overview' && <Overview data={data} go={go} onRun={onRun} onEdit={onEdit} onDelete={onDelete} user={user} />}
        {page === 'studio' && <div className="fx-page fx-page--full"><StudioPanel key={params.open || params.fresh || 'studio'} api={API} embedded initial={params.initial} openHistoryId={params.open} onBuilt={() => { refresh(); toast('Project built and saved to the library') }} /></div>}
        {page === 'initiatives' && <Initiatives params={params} refresh={refresh} toast={toast} onRun={onRun} onEdit={onEdit} />}
        {page === 'memory' && <MemoryPage scopeIds={mine && data ? (data.recent || []).map((r) => r.history_id) : null} go={go} refresh={refresh} toast={toast} onRun={onRun} onDelete={onDelete} />}
        {page === 'registry' && <RegistryPage data={data} />}
        {page === 'monitoring' && <MonitoringPage data={data} refresh={refresh} toast={toast} onRun={onRun} />}
        {page === 'workflow' && <WorkflowPage data={data} go={go} />}
        {page === 'activity' && <ActivityPage toast={toast} mineId={mine ? user.id : ''} />}
        {page === 'deliverables' && <DeliverablesPage data={data} go={go} onRun={onRun} onEdit={onEdit} />}
        {page === 'library' && <LibraryPage data={data} go={go} onRun={onRun} onEdit={onEdit} onDelete={onDelete} />}
        {page === 'docs' && <DocsPage />}
        {page === 'analytics' && <AnalyticsPage data={data} />}
        {page === 'history' && <HistoryPage toast={toast} go={go} mineId={mine ? user.id : ''} />}
        {page === 'health' && <HealthPage data={data} refresh={refresh} />}
        {page === 'settings' && <SettingsPage user={user} data={data} logout={logout} toast={toast} />}
      </main>
    </div>
    {runTarget && <RunModal api={API} projectId={runTarget.id} name={runTarget.name} onClose={() => { setRunTarget(null); refresh() }} />}
    {editTarget && <Editor project={editTarget} onClose={() => setEditTarget(null)} onChanged={refresh} />}
  </div>
}

export default function Factory({ user, logout }) {
  return <ToastProvider><Shell user={user} logout={logout} /></ToastProvider>
}
