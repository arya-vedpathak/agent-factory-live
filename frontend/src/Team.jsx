import { useCallback, useEffect, useState } from 'react'
import { Activity, AlertTriangle, Download, FolderKanban, LoaderCircle, LogOut, Play, Users, X, Sparkles } from 'lucide-react'
import { RunModal } from './Run.jsx'
import { getToken, installAuth, setToken, timeAgo, tokenUrl } from './team.js'
import './Team.css'

const API = (import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : ''))

async function post(path, body) {
  const res = await fetch(`${API}/api/team/${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  let data = null
  try { data = await res.json() } catch { /* not json */ }
  if (!res.ok) throw new Error((data && (typeof data.detail === 'string' ? data.detail : 'Please check the form.')) || `Request failed (${res.status})`)
  return data
}
async function get(path) {
  const res = await fetch(`${API}/api/team/${path}`)
  if (!res.ok) throw new Error(`Request failed (${res.status})`)
  return res.json()
}

function AuthScreen({ onDone, notice }) {
  const [mode, setMode] = useState('login')
  const [f, setF] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('')
    try {
      const data = await post(mode, mode === 'signup' ? f : { email: f.email, password: f.password })
      setToken(data.token); onDone(data.user)
    } catch (err) { setError(err.message === 'Failed to fetch' ? 'Cannot reach the backend. Start it with: uvicorn app:app --reload (port 8000).' : err.message) }
    setBusy(false)
  }
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  return (
    <div className="tm-auth">
      <form className="tm-card" onSubmit={submit}>
        <div className="tm-brand"><img src="/parivestra-logo.png" alt="" style={{ width: 26, height: 26, objectFit: 'contain' }} /><b>Parivestra Agent Factory</b></div>
        <h2>{mode === 'login' ? 'Log in to your team workspace' : 'Create your account'}</h2>
        <p className="tm-muted">Everyone on the team has their own account. Projects and activity are shared, so you can see what each teammate built.</p>
        {notice && <p className="tm-error"><AlertTriangle size={14} /> {notice}</p>}
        {mode === 'signup' && <label>Full name<input value={f.name} onChange={set('name')} placeholder="e.g. Arya Pathak" autoComplete="name" required minLength={2} /></label>}
        <label>Email<input type="email" value={f.email} onChange={set('email')} placeholder="you@company.com" autoComplete="email" required /></label>
        <label>Password<input type="password" value={f.password} onChange={set('password')} placeholder={mode === 'signup' ? 'At least 6 characters' : 'Your password'} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required minLength={mode === 'signup' ? 6 : 1} /></label>
        {error && <p className="tm-error"><AlertTriangle size={14} /> {error}</p>}
        <button className="tm-btn tm-btn--solid tm-wide" disabled={busy}>{busy ? <LoaderCircle size={14} className="tm-spin" /> : null}{mode === 'login' ? 'Log in' : 'Create account'}</button>
        <button type="button" className="tm-link" onClick={() => { setMode(mode === 'login' ? 'signup' : 'login'); setError('') }}>{mode === 'login' ? 'New here? Create an account' : 'Already have an account? Log in'}</button>
      </form>
    </div>
  )
}

function TeamPanel({ me, onClose }) {
  const [tab, setTab] = useState('members')
  const [members, setMembers] = useState([])
  const [activity, setActivity] = useState([])
  const [projects, setProjects] = useState([])
  const [who, setWho] = useState('')
  const [run, setRun] = useState(null)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try {
      const q = who ? `?user_id=${who}` : ''
      const [m, a, p] = await Promise.all([get('members'), get(`activity${q}${q ? '&' : '?'}limit=150`), get(`projects${q}`)])
      setMembers(m.members); setActivity(a.activity); setProjects(p.projects); setError('')
    } catch (e) { setError(e.message) }
  }, [who])
  useEffect(() => {
    load()
    const t = setInterval(load, 10000)
    return () => clearInterval(t)
  }, [load])

  const pick = (id, to) => { setWho(String(id)); setTab(to) }
  const filter = (
    <select value={who} onChange={(e) => setWho(e.target.value)} aria-label="Filter by member">
      <option value="">Everyone</option>
      {members.map((m) => <option key={m.id} value={m.id}>{m.name}{m.id === me.id ? ' (you)' : ''}</option>)}
    </select>
  )
  return (
    <div className="tm-overlay" role="dialog" aria-label="Team workspace">
      <div className="tm-top"><div className="tm-title"><Users size={17} /><b>Team workspace</b><span>{members.length} member{members.length === 1 ? '' : 's'}</span></div><button className="tm-icon" onClick={onClose} aria-label="Close"><X size={18} /></button></div>
      <div className="tm-tabs">
        {[['members', 'Members', Users], ['activity', 'Activity', Activity], ['projects', 'Projects', FolderKanban]].map(([k, l, I]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}><I size={14} /> {l}</button>)}
        <span className="tm-spacer" />
        {tab !== 'members' && filter}
      </div>
      <div className="tm-body">
        {error && <p className="tm-error"><AlertTriangle size={14} /> {error}</p>}

        {tab === 'members' && (
          <div className="tm-members">
            {members.map((m) => (
              <div className="tm-member" key={m.id}>
                <div className="tm-avatar">{m.name.slice(0, 1).toUpperCase()}</div>
                <div className="tm-member-info"><b>{m.name}{m.id === me.id && <em> you</em>}</b><small>{m.email}</small><small>Joined {new Date(m.created_at).toLocaleDateString()} · active {timeAgo(m.last_active)}</small></div>
                <div className="tm-stats"><span><b>{m.projects}</b> projects</span><span><b>{m.actions}</b> actions</span></div>
                <div className="tm-member-actions"><button className="tm-btn" onClick={() => pick(m.id, 'projects')}>Their projects</button><button className="tm-btn" onClick={() => pick(m.id, 'activity')}>Their activity</button></div>
              </div>
            ))}
          </div>
        )}

        {tab === 'activity' && (
          <ul className="tm-feed">
            {activity.length === 0 && <li className="tm-empty">No activity yet.</li>}
            {activity.map((a) => (
              <li key={a.id}>
                <div className="tm-avatar tm-avatar--sm">{(a.user_name || '?').slice(0, 1).toUpperCase()}</div>
                <div><span><b>{a.user_name}</b> {a.action}{a.project_name ? <> <i>{a.project_name}</i></> : null}</span>{a.detail && <small className="tm-quote">“{a.detail}”</small>}</div>
                <time>{timeAgo(a.created_at)}</time>
              </li>
            ))}
          </ul>
        )}

        {tab === 'projects' && (
          <div className="tm-projects">
            {projects.length === 0 && <div className="tm-empty">No projects yet.</div>}
            {projects.map((p) => (
              <div className="tm-project" key={p.history_id}>
                <div className="tm-project-main"><b>{p.name}</b><small>{p.prompt}</small><small>By <b>{p.created_by}</b> · {timeAgo(p.created_at)}</small></div>
                <span className={`tm-badge tm-badge--${p.kind}`}>{p.kind === 'studio' ? 'Studio' : 'Initiative'}</span>
                {p.project_id && <button className="tm-btn tm-btn--solid" onClick={() => setRun(p)}><Play size={13} /> Run</button>}
                {p.project_id && <a className="tm-btn" href={tokenUrl(`${API}/api/download/${p.project_id}`)}><Download size={13} /> ZIP</a>}
              </div>
            ))}
          </div>
        )}
      </div>
      {run && <RunModal api={API} projectId={run.project_id} name={run.name} onClose={() => { setRun(null); load() }} />}
    </div>
  )
}

// Wraps the whole app: nothing is shown until the person is logged in, then adds a small team chip.
export default function TeamGate({ children }) {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(Boolean(getToken()))
  const [notice, setNotice] = useState('')
  const [panel, setPanel] = useState(false)

  const logout = useCallback((message = '') => { setToken(''); setUser(null); setPanel(false); setNotice(message) }, [])
  useEffect(() => { installAuth(() => logout('Your session expired. Please log in again.')) }, [logout])
  useEffect(() => {
    if (!getToken()) { setChecking(false); return }
    fetch(`${API}/api/team/me`).then((r) => (r.ok ? r.json() : null)).then((d) => { if (d?.user) setUser(d.user) }).catch(() => {}).finally(() => setChecking(false))
  }, [])

  if (checking) return <div className="tm-auth"><LoaderCircle className="tm-spin" size={22} /></div>
  if (!user) return <AuthScreen onDone={(u) => { setNotice(''); setUser(u) }} notice={notice} />
  return (
    <>
      {typeof children === 'function' ? children({ user, logout: () => logout(), openTeam: () => setPanel(true) }) : children}
      {panel && <TeamPanel me={user} onClose={() => setPanel(false)} />}
    </>
  )
}
