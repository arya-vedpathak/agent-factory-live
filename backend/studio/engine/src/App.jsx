import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Icon, iconFor } from './icons'
import { setCurrency } from './format'
import { applyTheme, store } from './theme'
import { Avatar, Menu, Modal, Spinner, Switch, UIProvider, useUI } from './ui'
import Dashboard from './Dashboard'
import EntityPage from './EntityPage'
import Scraper from './Scraper'

const useHash = () => { const [h, setH] = useState(location.hash || '#/'); useEffect(() => { const f = () => setH(location.hash || '#/'); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, []); return h }

function Login({ adapter, onDone, bp }) {
  const [email, setEmail] = useState(''); const [pw, setPw] = useState(''); const [show, setShow] = useState(false); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false)
  const go = async (e) => { e.preventDefault(); setBusy(true); setErr(''); try { await adapter.login(email, pw); onDone() } catch (x) { setErr(x.message) } finally { setBusy(false) } }
  const mods = (bp?.entities || []).slice(0, 4)
  return <div className="login">
    <aside className="login-art"><div className="login-brand"><span className="logo lg">{(bp?.name || 'A')[0]}</span><b>{bp?.name}</b></div>
      <div><h2>{bp?.tagline || 'Everything your team needs, in one place.'}</h2><ul>{mods.map((e) => <li key={e.key}><span><Icon name={iconFor(e.icon, e.label)} size={16} /></span>{e.label}</li>)}</ul></div>
      <small>Secure sign-in · Real-time updates · Works on any device</small><div className="orb o1" /><div className="orb o2" /></aside>
    <main className="login-main"><form onSubmit={go} className="login-card"><h1>Welcome back</h1><p className="muted">Sign in to {bp?.name || 'your workspace'}</p>
      <div className="field"><label htmlFor="em">Email</label><input id="em" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} autoFocus placeholder="you@company.com" /></div>
      <div className="field"><label htmlFor="pw">Password</label><div className="affix"><input id="pw" type={show ? 'text' : 'password'} autoComplete="current-password" required value={pw} onChange={(e) => setPw(e.target.value)} /><button type="button" className="link-btn" onClick={() => setShow(!show)}>{show ? 'Hide' : 'Show'}</button></div></div>
      {err && <div className="banner err"><Icon name="alert" size={16} />{err}</div>}
      <button className="btn primary lg block" disabled={busy}>{busy ? <><Spinner /> Signing in…</> : 'Sign in'}</button></form></main></div>
}

function Palette({ adapter, bp, onClose, go, toggleTheme }) {
  const [q, setQ] = useState(''); const [hits, setHits] = useState([]); const [i, setI] = useState(0); const input = useRef(null)
  useEffect(() => { input.current?.focus() }, [])
  const base = useMemo(() => [{ label: 'Dashboard', hint: 'Go to', icon: 'grid', run: () => go('#/') },
    ...bp.entities.map((e) => ({ label: e.label, hint: 'Go to', icon: e.iconName, run: () => go(`#/e/${e.key}`) })),
    ...bp.entities.map((e) => ({ label: `New ${e.singular.toLowerCase()}`, hint: 'Create', icon: 'plus', run: () => go(`#/e/${e.key}?new=1`) })),
    ...(bp.features?.scraper ? [{ label: 'Web scraper', hint: 'Go to', icon: 'spider', run: () => go('#/scraper') }] : []),
    { label: 'Settings', hint: 'Go to', icon: 'settings', run: () => go('#/settings') }, { label: 'Toggle light / dark', hint: 'Theme', icon: 'moon', run: toggleTheme }], [bp])
  useEffect(() => {
    const text = q.trim(); if (text.length < 2) { setHits([]); return }
    const t = setTimeout(async () => {
      const out = []
      for (const e of bp.entities.filter((x) => x.fields.some((f) => f.searchable)).slice(0, 8)) {
        try { const r = await adapter.list(e.key, { q: text, page_size: 3 }); for (const row of r.items) out.push({ label: String(row[e.title_field] ?? `#${row.id}`), hint: e.singular, icon: e.iconName, run: () => go(`#/e/${e.key}?open=${row.id}`) }) } catch { /* ignore */ }
      }
      setHits(out)
    }, 180)
    return () => clearTimeout(t)
  }, [q])
  const items = [...hits, ...base.filter((b) => !q || b.label.toLowerCase().includes(q.toLowerCase()))].slice(0, 12)
  const pick = (it) => { onClose(); it?.run() }
  return <Modal onClose={onClose}><div className="palette">
    <div className="palette-input"><Icon name="search" size={18} /><input ref={input} value={q} placeholder="Search records, pages and actions…" onChange={(e) => { setQ(e.target.value); setI(0) }} onKeyDown={(e) => { if (e.key === 'ArrowDown') { e.preventDefault(); setI((x) => Math.min(items.length - 1, x + 1)) } if (e.key === 'ArrowUp') { e.preventDefault(); setI((x) => Math.max(0, x - 1)) } if (e.key === 'Enter') pick(items[i]) }} /><kbd>Esc</kbd></div>
    <ul className="palette-list">{items.map((it, k) => <li key={k} className={k === i ? 'on' : ''} onMouseEnter={() => setI(k)} onClick={() => pick(it)}><span className="pi"><Icon name={it.icon} size={16} /></span><span>{it.label}</span><small>{it.hint}</small></li>)}{!items.length && <li className="muted">No results</li>}</ul></div></Modal>
}

function Settings({ adapter, bp, mode, setMode, user }) {
  const [health, setHealth] = useState(null)
  useEffect(() => { if (adapter.mode === 'rest') fetch('/api/health').then((r) => r.json()).then(setHealth).catch(() => setHealth({ status: 'down' })) }, [])
  const swatches = Array.from({ length: 8 }, (_, i) => `var(--c${i})`)
  return <div className="page narrow">
    <header className="page-head"><div className="page-title"><span className="page-icon"><Icon name="settings" size={20} /></span><div><h1>Settings</h1><p className="muted">Appearance, account and system information</p></div></div></header>
    <section className="card set-sec"><h3>Appearance</h3><p className="muted">The theme follows the design chosen for {bp.name}. Switch mode on this device:</p>
      <div className="mode-pick">{[['design', 'Default', 'sparkles'], ['light', 'Light', 'sun'], ['dark', 'Dark', 'moon']].map(([k, l, ic]) => <button key={k} className={mode === k ? 'on' : ''} onClick={() => setMode(k)}><Icon name={ic} size={18} />{l}</button>)}</div>
      <div className="swatches">{swatches.map((c, i) => <i key={i} style={{ background: c }} />)}<span className="muted small">Brand & chart colours</span></div></section>
    <section className="card set-sec"><h3>Account</h3>{user ? <div className="acct"><Avatar text={user.name || user.email} size={44} /><div><b>{user.name}</b><span className="muted">{user.email} · {user.role}</span></div></div> : <p className="muted">Preview mode: sign-in is enabled in the downloaded app.</p>}</section>
    <section className="card set-sec"><h3>System</h3><dl className="details">
      <div><dt>Application</dt><dd>{bp.name}</dd></div><div><dt>Modules</dt><dd>{bp.entities.length}</dd></div>
      <div><dt>Status</dt><dd>{adapter.mode === 'local' ? 'Preview (in your browser)' : health ? <span className={`yes-no ${health.status === 'ok' ? 'on' : ''}`}><i />{health.status === 'ok' ? 'Operational' : 'Unavailable'}</span> : '…'}</dd></div>
      <div><dt>API documentation</dt><dd>{adapter.mode === 'rest' ? <a href="/docs" target="_blank" rel="noreferrer">/docs</a> : '—'}</dd></div></dl></section>
  </div>
}

function Shell({ adapter, bp, preview, onLogout }) {
  const { toast } = useUI()
  const hash = useHash(); const go = (h) => { location.hash = h }
  const [navOpen, setNavOpen] = useState(false); const [collapsed, setCollapsed] = useState(() => store.get('nav_collapsed', false))
  const [mode, setModeState] = useState(() => store.get('theme_mode', 'design')); const [actual, setActual] = useState('light')
  const [palette, setPalette] = useState(false); const [feed, setFeed] = useState([]); const [unread, setUnread] = useState(0); const [user, setUser] = useState(null); const [online, setOnline] = useState(true)
  const setMode = (m) => { setModeState(m); store.set('theme_mode', m) }
  useEffect(() => { setActual(applyTheme(bp, mode === 'design' ? null : mode)) }, [bp, mode])
  useEffect(() => { if (adapter.mode === 'rest') adapter.me().then(setUser).catch(() => {}) }, [])
  useEffect(() => adapter.subscribe((k) => { setFeed((f) => [{ entity: k, at: new Date() }, ...f].slice(0, 30)); setUnread((u) => u + 1) }), [adapter])
  useEffect(() => { const f = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette(true) } }; addEventListener('keydown', f); return () => removeEventListener('keydown', f) }, [])
  useEffect(() => { const on = () => setOnline(true), off = () => setOnline(false); addEventListener('online', on); addEventListener('offline', off); return () => { removeEventListener('online', on); removeEventListener('offline', off) } }, [])
  useEffect(() => setNavOpen(false), [hash])
  const toggleTheme = () => setMode(actual === 'dark' ? 'light' : 'dark')
  const ents = useMemo(() => bp.entities.map((e) => ({ ...e, iconName: iconFor(e.icon, e.label), fmap: Object.fromEntries(e.fields.map((f) => [f.name, f])) })), [bp])
  const route = hash.replace(/^#\/?/, '').split('?')[0]
  const key = route.startsWith('e/') ? route.slice(2) : null
  const entity = key ? ents.find((e) => e.key === key) : null
  const page = entity ? 'entity' : route === 'scraper' && bp.features?.scraper ? 'scraper' : route === 'settings' ? 'settings' : 'dashboard'
  const groups = []; for (const e of ents) { let g = groups.find((x) => x.name === e.group); if (!g) groups.push((g = { name: e.group, items: [] })); g.items.push(e) }
  const d = bp.design || {}
  const crumbs = page === 'entity' ? [entity.group, entity.label] : page === 'scraper' ? ['Tools', 'Web scraper'] : page === 'settings' ? ['Workspace', 'Settings'] : ['Overview', 'Dashboard']
  const nameShown = user?.name || (preview ? 'Preview user' : 'Account')

  return <div className={`shell ${preview ? 'preview' : ''} ${collapsed ? 'collapsed' : ''}`} data-layout={d.layout || 'sidebar'} data-card={d.card || 'flat'} data-density={d.density || 'cozy'} data-kpi={d.kpi || 'plain'}>
    <nav className={`side ${navOpen ? 'open' : ''}`} aria-label="Main">
      <div className="side-top"><a className="brand" href="#/"><span className="logo">{bp.name[0]}</span><span className="brand-text"><b>{bp.name}</b><small>{(bp.meta?.domains || []).length ? 'Business suite' : 'Workspace'}</small></span></a>
        <button className="icon-btn sm collapse-btn" onClick={() => { setCollapsed(!collapsed); store.set('nav_collapsed', !collapsed) }} aria-label="Collapse menu"><Icon name="sidebar" size={16} /></button></div>
      <button className="side-search" onClick={() => setPalette(true)}><Icon name="search" size={15} /><span>Search…</span><kbd>Ctrl K</kbd></button>
      <div className="side-scroll">
        <div className="group">Overview</div>
        <a className={`nav ${page === 'dashboard' ? 'active' : ''}`} href="#/" title="Dashboard"><Icon name="grid" size={17} /><span>Dashboard</span></a>
        {groups.map((g) => <div key={g.name}><div className="group">{g.name}</div>{g.items.map((e) => <a key={e.key} href={`#/e/${e.key}`} title={e.label} className={`nav ${key === e.key ? 'active' : ''}`}><Icon name={e.iconName} size={17} /><span>{e.label}</span></a>)}</div>)}
        {bp.features?.scraper && <><div className="group">Tools</div><a className={`nav ${page === 'scraper' ? 'active' : ''}`} href="#/scraper" title="Web scraper"><Icon name="spider" size={17} /><span>Web scraper</span></a></>}
      </div>
      <div className="side-bottom">
        <a className={`nav ${page === 'settings' ? 'active' : ''}`} href="#/settings" title="Settings"><Icon name="settings" size={17} /><span>Settings</span></a>
        <div className={`sys-status ${online ? '' : 'off'}`}><span className="live-dot" /><span>{online ? 'All systems operational' : 'You are offline'}</span></div>
      </div>
    </nav>
    {navOpen && <div className="scrim" onClick={() => setNavOpen(false)} />}
    <div className="main-col">
      <header className="topbar">
        <button className="icon-btn burger" onClick={() => setNavOpen(true)} aria-label="Menu"><Icon name="menu" /></button>
        <div className="crumbs"><span className="muted">{crumbs[0]}</span><Icon name="chevronRight" size={14} /><b>{crumbs[1]}</b></div>
        <div className="top-actions">
          <button className="top-search" onClick={() => setPalette(true)}><Icon name="search" size={16} /><span>Search anything…</span><kbd>Ctrl K</kbd></button>
          <button className="icon-btn" onClick={toggleTheme} aria-label="Toggle theme" title="Toggle light/dark"><Icon name={actual === 'dark' ? 'sun' : 'moon'} /></button>
          <Menu trigger={(t) => <button className="icon-btn bell" onClick={() => { t(); setUnread(0) }} aria-label="Notifications"><Icon name="bell" />{unread > 0 && <span className="dot-count">{unread > 9 ? '9+' : unread}</span>}</button>}>
            <div className="menu-title">Notifications</div>
            {feed.length ? feed.slice(0, 8).map((f, i) => { const e = ents.find((x) => x.key === f.entity); return <a key={i} className="menu-item" href={e ? `#/e/${e.key}` : '#/'}><Icon name={e?.iconName || 'activity'} size={15} /><span>{e?.label || f.entity} updated</span><small className="muted">{f.at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small></a> }) : <div className="menu-empty muted">You are all caught up.</div>}
          </Menu>
          <Menu trigger={(t) => <button className="user-btn" onClick={t} aria-label="Account"><Avatar text={nameShown} size={32} /></button>}>
            <div className="menu-user"><b>{nameShown}</b><small className="muted">{user?.email || (preview ? 'Live preview' : '')}</small></div><div className="menu-sep" />
            <a className="menu-item" href="#/settings"><Icon name="settings" size={15} /> Settings</a>
            <button className="menu-item" onClick={toggleTheme}><Icon name={actual === 'dark' ? 'sun' : 'moon'} size={15} /> {actual === 'dark' ? 'Light' : 'Dark'} mode</button>
            {adapter.mode === 'rest' && <><div className="menu-sep" /><button className="menu-item danger" onClick={onLogout}><Icon name="logout" size={15} /> Sign out</button></>}
          </Menu>
        </div>
      </header>
      <main className="content">
        {page === 'entity' && <EntityPage key={entity.key} adapter={adapter} bp={bp} entity={entity} hash={hash} go={go} />}
        {page === 'dashboard' && <Dashboard adapter={adapter} bp={{ ...bp, entities: ents }} go={go} user={user} feed={feed} />}
        {page === 'scraper' && <Scraper adapter={adapter} bp={{ ...bp, entities: ents }} />}
        {page === 'settings' && <Settings adapter={adapter} bp={bp} mode={mode} setMode={setMode} user={user} />}
      </main>
    </div>
    {palette && <Palette adapter={adapter} bp={{ ...bp, entities: ents }} go={go} onClose={() => setPalette(false)} toggleTheme={toggleTheme} />}
  </div>
}

export default function App({ adapter, preview }) {
  const [bp, setBp] = useState(null); const [auth, setAuth] = useState('loading')
  const boot = useCallback(async () => {
    try {
      if (adapter.mode === 'rest') {
        const c = await adapter.authConfig()
        if (c.auth_required && !adapter.hasToken()) { setAuth('login'); try { const m = await adapter.meta(); setBp(m); applyTheme(m, store.get('theme_mode', 'design') === 'design' ? null : store.get('theme_mode')) } catch { /* meta is public */ } return }
        adapter.onAuthFail(() => setAuth('login'))
      }
      const m = await adapter.meta(); setBp(m); setCurrency(m.brand.currency); document.title = m.name; setAuth('ok')
    } catch { setAuth('error') }
  }, [adapter])
  useEffect(() => { boot() }, [boot])
  if (auth === 'loading') return <div className="boot"><Spinner size={26} /></div>
  if (auth === 'error') return <div className="boot"><div className="card boot-card"><Icon name="alert" size={26} /><h2>Cannot reach the server</h2><p className="muted">Check that the backend is running, then try again.</p><button className="btn primary" onClick={boot}>Retry</button></div></div>
  return <UIProvider>{auth === 'login' ? <Login adapter={adapter} bp={bp} onDone={boot} /> : <Shell adapter={adapter} bp={bp} preview={preview} onLogout={() => { adapter.logout(); setAuth('login') }} />}</UIProvider>
}
