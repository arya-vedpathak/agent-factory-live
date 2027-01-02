import { useCallback, useEffect, useMemo, useState } from 'react'
import { Activity, ArrowRight, Bot, BrainCircuit, CheckCircle2, Cpu, Database, Download, ExternalLink, FileText, LoaderCircle, Mic, Play, Plus, RefreshCw, Search, Square, Trash2, Workflow, X } from 'lucide-react'
import { Avatar, Card, Empty, PageHead, Pill, Progress } from './ui'
import { ago, download, fmtDate, req, saveFile, toCSV } from './api'

// ---------------- Memory Context ----------------
export function MemoryPage({ scopeIds, go, refresh, toast, onRun, onDelete }) {
  const [mem, setMem] = useState([]); const [facts, setFacts] = useState([]); const [q, setQ] = useState(''); const [sel, setSel] = useState(null); const [fact, setFact] = useState(''); const [probe, setProbe] = useState(''); const [hits, setHits] = useState(null); const [loading, setLoading] = useState(true)
  const load = useCallback(async () => {
    try { const [m, f] = await Promise.all([req('/api/memory'), req('/api/studio/memory')]); setMem(m.memories || []); setFacts(f.facts || []) } catch (e) { toast(e.message, 'err') } finally { setLoading(false) }
  }, [])
  useEffect(() => { load() }, [load])
  const list = mem.filter((m) => !scopeIds || scopeIds.includes(m.id)).filter((m) => !q || `${m.project_name} ${m.prompt}`.toLowerCase().includes(q.toLowerCase()))
  const voice = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SR) return toast('Voice search needs Chrome or Edge.', 'info')
    const r = new SR(); r.lang = 'en-IN'; r.onresult = (e) => setQ(e.results[0][0].transcript.trim()); r.onerror = () => toast('Voice search failed. Try again.', 'err'); r.start(); toast('Listening…', 'info')
  }
  const addFact = async () => { if (fact.trim().length < 3) return; try { await req('/api/studio/memory/facts', { method: 'POST', body: { text: fact.trim(), scope: 'global' } }); setFact(''); toast('Preference pinned. It applies to every new build.'); load() } catch (e) { toast(e.message, 'err') } }
  const delFact = async (id) => { await req(`/api/studio/memory/facts/${id}`, { method: 'DELETE' }); load() }
  const runProbe = async () => { if (probe.trim().length < 3) return; try { const a = await req('/api/studio/analyze', { method: 'POST', body: { prompt: probe, options: {} } }); setHits(a) } catch (e) { toast(e.message, 'err') } }
  const pid = sel?.outcome?.build?.project_id
  return <div className="fx-page">
    <PageHead icon={Database} title="Memory Context" sub="Everything the factory remembers: every project, your pinned preferences, and what it recalls for a new requirement." />
    <div className="fx-split fx-split--memory">
      <Card title="Project memory" sub={`${mem.length} saved project${mem.length === 1 ? '' : 's'}`} pad={false}>
        <div className="fx-toolbar"><div className="fx-search"><Search size={15} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search project names and briefs…" />{q && <button onClick={() => setQ('')} aria-label="Clear"><X size={14} /></button>}</div><button className="fx-icon-btn" onClick={voice} title="Voice search" aria-label="Voice search"><Mic size={16} /></button></div>
        {loading ? <div className="fx-skel m" /> : list.length ? <ul className="fx-mem-list">{list.map((m) => <li key={m.id} className={sel?.id === m.id ? 'on' : ''}><button onClick={() => setSel(m)}><b>{m.project_name || 'Untitled project'}</b><small>{(m.prompt || '').slice(0, 110)}</small></button><Pill tone={m.requirements?.studio ? 'run' : 'idle'}>{m.requirements?.studio ? 'Studio' : 'Starter'}</Pill></li>)}</ul>
          : <Empty icon={Database} title={q ? 'No matching projects' : 'Nothing saved yet'} />}
      </Card>
      <div className="fx-col">
        {sel ? <Card title={sel.project_name} sub={sel.requirements?.ai_mode === 'unsloth' ? 'Built with Unsloth AI' : 'Built from tested blueprints'} action={<button className="fx-icon-btn" onClick={() => setSel(null)} aria-label="Close"><X size={16} /></button>}>
          <p className="fx-p">{sel.prompt}</p>
          {sel.requirements?.features?.length > 0 && <><h4 className="fx-h4">Features / modules</h4><div className="fx-tags">{sel.requirements.features.map((f, i) => <span key={i}>{f}</span>)}</div></>}
          {sel.plan?.tasks?.length > 0 && <><h4 className="fx-h4">Plan</h4><ol className="fx-ol">{sel.plan.tasks.slice(0, 10).map((t, i) => <li key={i}>{typeof t === 'string' ? t : t.title || JSON.stringify(t)}</li>)}</ol></>}
          <div className="fx-row fx-wrap fx-mt">
            <button className="fx-btn" onClick={() => go(sel.requirements?.studio ? 'studio' : 'initiatives', { open: sel.id })}><ExternalLink size={15} /> Open</button>
            <button className="fx-btn" disabled={!pid} onClick={() => onRun({ project_id: pid, name: sel.project_name })}><Play size={15} /> Run</button>
            <button className="fx-btn" disabled={!pid} onClick={() => download(pid)}><Download size={15} /> ZIP</button>
            <button className="fx-btn fx-btn--danger" onClick={async () => { if (await onDelete({ history_id: sel.id, name: sel.project_name })) { setSel(null); load() } }}><Trash2 size={15} /> Remove</button></div>
        </Card> : null}
        <Card title="Pinned preferences" sub="Applied to every new build (currency, colour, backend…)">
          <ul className="fx-facts">{facts.map((f) => <li key={f.id}><BrainCircuit size={14} /><span>{f.text}</span><button className="fx-icon-btn sm" onClick={() => delFact(f.id)} aria-label="Forget"><Trash2 size={14} /></button></li>)}{!facts.length && <li className="fx-muted">No preferences yet. Try “Always use INR” or “Prefer Node backend”.</li>}</ul>
          <div className="fx-row"><input className="fx-input" value={fact} onChange={(e) => setFact(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && addFact()} placeholder="Add a preference…" /><button className="fx-btn" onClick={addFact}><Plus size={15} /> Pin</button></div>
        </Card>
        <Card title="Recall test" sub="See which earlier projects and domains the factory would use for a new requirement.">
          <div className="fx-row"><input className="fx-input" value={probe} onChange={(e) => setProbe(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && runProbe()} placeholder="e.g. clinic appointments with billing" /><button className="fx-btn" onClick={runProbe}><Search size={15} /> Recall</button></div>
          {hits && <div className="fx-mt"><div className="fx-tags">{hits.domains.map((d) => <span key={d.key}>{d.name}</span>)}{!hits.domains.length && <span>No ready-made domain: AI designs a custom model</span>}<span>{hits.platform}</span></div>
            {hits.memory.similar.length ? <ul className="fx-ol">{hits.memory.similar.map((s) => <li key={s.history_id}><b>{s.name}</b> · {s.entities.slice(0, 5).join(', ')}</li>)}</ul> : <p className="fx-muted fx-small">No similar earlier projects.</p>}</div>}
        </Card>
      </div>
    </div>
  </div>
}

// ---------------- Agent Registry ----------------
export function RegistryPage({ data }) {
  const agents = data?.agents || []
  return <div className="fx-page">
    <PageHead icon={Bot} title="Agent Registry" sub={`${agents.length} agents make up the factory. Each owns one step of turning a brief into working software.`} />
    <div className="fx-registry">{agents.map((a, i) => <Card key={a.key} className="fx-reg">
      <div className="fx-reg-top"><span className="fx-reg-n">{String(i + 1).padStart(2, '0')}</span><div><h3>{a.name}</h3><span className="fx-muted fx-small">Stage: {a.stage}</span></div><Pill>{a.status === 'completed' ? 'Ready' : a.status === 'running' ? 'Running' : 'Idle'}</Pill></div>
      <p className="fx-p">{a.role}</p>
      <dl className="fx-dl"><div><dt>Input</dt><dd>{a.inputs}</dd></div><div><dt>Output</dt><dd>{a.outputs}</dd></div><div><dt>Engine</dt><dd>{a.model === 'deterministic' ? 'Tested rules & templates' : `Unsloth · ${a.model}`}</dd></div><div><dt>Runs</dt><dd>{a.runs} · last {ago(a.last_run)}</dd></div></dl>
    </Card>)}{!agents.length && <Card><Empty icon={Bot} title="Loading…" /></Card>}</div>
  </div>
}

// ---------------- Agent Monitoring ----------------
export function MonitoringPage({ data, refresh, toast, onRun }) {
  const [check, setCheck] = useState(null); const [testing, setTesting] = useState(false); const [logs, setLogs] = useState(null)
  const ai = check || data?.ai || {}
  const test = async () => { setTesting(true); try { setCheck(await req('/api/studio/llm-check')) } catch (e) { setCheck({ ...ai, reachable: false, error: e.message }) } finally { setTesting(false) } }
  const [saving, setSaving] = useState('')
  const choose = async (id) => {
    setSaving(id)
    try { const st = await req('/api/studio/ai-provider', { method: 'POST', body: { provider: id } }); setCheck(st); toast(`AI engine: ${id === 'auto' ? 'Auto (Unsloth, else Groq)' : id === 'groq' ? 'Groq' : 'Unsloth Studio'}`); refresh() }
    catch (e) { toast(e.message) } finally { setSaving('') }
  }
  const [setup, setSetup] = useState(null); const [form, setForm] = useState(null); const [savingSet, setSavingSet] = useState(false)
  const openSetup = async () => { try { const st = await req('/api/studio/ai-settings'); setSetup(st); setForm({ unsloth: { base: st.unsloth.base, model: st.unsloth.model, key: '' }, groq: { model: st.groq.model, key: '' } }) } catch (e) { toast(e.message) } }
  const upd = (p, f, v) => setForm((x) => ({ ...x, [p]: { ...x[p], [f]: v } }))
  const saveSetup = async () => {
    setSavingSet(true)
    try { const r = await req('/api/studio/ai-settings', { method: 'POST', body: form }); setCheck(r.status); setSetup(null); toast('Engine settings saved for the whole team'); refresh() }
    catch (e) { toast(e.message) } finally { setSavingSet(false) }
  }
  const options = ai.options || [{ id: 'auto', label: 'Auto', configured: true }, { id: 'unsloth', label: 'Unsloth Studio', configured: true }, { id: 'groq', label: 'Groq', configured: false }]
  const stop = async (id) => { await req(`/api/studio/runs/${id}/stop`, { method: 'POST' }); toast('App stopped'); refresh() }
  const showLogs = async (id) => { const d = await req(`/api/studio/runs/${id}/logs?lines=300`); setLogs({ id, text: d.logs }) }
  const runs = (data?.runs || []).filter((r) => r.status !== 'stopped')
  return <div className="fx-page">
    <PageHead icon={Activity} title="Agent Monitoring" sub="Live state of the AI engine, builds in progress, agents and apps running on this machine."><button className="fx-btn" onClick={refresh}><RefreshCw size={15} /> Refresh</button></PageHead>
    <div className="fx-split">
      <Card title="AI engine" sub={`${ai.provider || 'Unsloth Studio'} (OpenAI-compatible)${ai.choice === 'auto' ? ' · chosen automatically' : ''}`} action={<button className="fx-btn sm" onClick={test} disabled={testing}>{testing ? <LoaderCircle size={14} className="fx-spin" /> : <Cpu size={14} />} Test connection</button>}>
        <div className="fx-engine-pick" role="radiogroup" aria-label="AI engine">
          {options.map((o) => <button key={o.id} role="radio" aria-checked={(ai.choice || 'auto') === o.id} className={`fx-btn sm${(ai.choice || 'auto') === o.id ? ' fx-btn--primary' : ''}`} disabled={!!saving} title={o.configured ? '' : 'No API key set for this engine yet'} onClick={() => choose(o.id)}>
            {saving === o.id ? <LoaderCircle size={13} className="fx-spin" /> : null}{o.id === 'auto' ? 'Auto' : o.label}{!o.configured && ' (no key)'}</button>)}
        </div>
        <p className="fx-muted fx-small fx-mb">Auto uses Unsloth Studio when it answers and switches to Groq when it doesn't. The choice applies to the whole team. <button className="fx-link" onClick={openSetup}>Engine settings</button></p>
        <dl className="fx-dl fx-dl--2"><div><dt>Status</dt><dd>{ai.reachable === true ? <Pill tone="ok">Connected</Pill> : ai.reachable === false ? <Pill tone="bad">Unreachable</Pill> : ai.configured ? <Pill tone="warn">Configured · not tested</Pill> : <Pill tone="bad">No API key</Pill>}</dd></div>
          <div><dt>Model</dt><dd>{ai.model || '—'}</dd></div><div><dt>Server</dt><dd className="fx-mono">{ai.base_url || '—'}</dd></div><div><dt>Engine in use</dt><dd>{ai.provider || '—'}</dd></div></dl>
        {ai.error && <div className="fx-banner fx-banner--err">{ai.error}</div>}
        <p className="fx-muted fx-small fx-mt">Without the AI engine every build still works from tested domain blueprints; AI only tailors them or designs models for unknown domains.</p>
      </Card>
      <Card title="Builds in progress" sub="Across the whole team">
        {data?.active_builds?.length ? <ul className="fx-live">{data.active_builds.map((b, i) => <li key={i}><LoaderCircle size={16} className="fx-spin" /><div><b>{b.name}</b><small>{b.kind === 'refine' ? 'Refinement' : 'New build'} · stage {b.stage} · {b.seconds}s</small></div><Progress value={((data.stages.indexOf(b.stage) + 1) / data.stages.length) * 100} /></li>)}</ul> : <Empty icon={CheckCircle2} title="No builds running" body="New builds appear here live." />}
      </Card>
    </div>
    <Card title="Agents" sub="Status updates every few seconds">
      <div className="fx-agent-grid fx-agent-grid--4">{(data?.agents || []).map((a) => <div className="fx-agent" key={a.key}><div className="fx-agent-top"><b>{a.name}</b><span className="fx-agent-pct">{a.progress}%</span></div><Pill>{a.status === 'completed' ? 'Completed' : a.status === 'running' ? 'Running' : a.status === 'queued' ? 'Queued' : 'Idle'}</Pill><Progress value={a.progress} tone={a.status === 'running' ? 'brand' : a.status === 'completed' ? 'ok' : 'idle'} /><p>{a.runs} runs · last {ago(a.last_run)}</p></div>)}</div>
    </Card>
    <Card title="Running apps" sub="Generated projects started on this machine (ports 9100–9199)" pad={false}>
      {runs.length ? <table className="fx-table"><thead><tr><th>Project</th><th>Kind</th><th>Status</th><th>Address</th><th /></tr></thead><tbody>{runs.map((r) => <tr key={r.project_id}><td><b>{r.project_id}</b></td><td>{r.kind}</td><td><Pill>{r.status}</Pill>{r.error && <small className="fx-bad"> {r.error}</small>}</td><td>{r.url ? <a href={r.url} target="_blank" rel="noreferrer">{r.url}</a> : '—'}</td>
        <td className="fx-right fx-nowrap"><button className="fx-btn sm" onClick={() => onRun({ project_id: r.project_id, name: r.project_id })}>Open</button> <button className="fx-btn sm" onClick={() => showLogs(r.project_id)}><FileText size={13} /> Logs</button> <button className="fx-btn sm fx-btn--danger" onClick={() => stop(r.project_id)}><Square size={12} /> Stop</button></td></tr>)}</tbody></table>
        : <Empty icon={Play} title="No apps running" body="Use Run & verify on any project to start it here." />}
    </Card>
    {setup && form && <div className="fx-overlay" onMouseDown={(e) => e.target === e.currentTarget && setSetup(null)}><div className="fx-modal">
      <header className="fx-modal-head"><h3>Engine settings</h3><button className="fx-icon-btn" onClick={() => setSetup(null)}><X size={18} /></button></header>
      <div className="fx-engine-form">
        <h4 className="fx-h4">Unsloth Studio</h4>
        <label>Server address<input className="fx-input" value={form.unsloth.base} onChange={(e) => upd('unsloth', 'base', e.target.value)} placeholder="https://xxxx.trycloudflare.com/v1" /></label>
        <label>API key<input className="fx-input" type="password" autoComplete="off" value={form.unsloth.key} onChange={(e) => upd('unsloth', 'key', e.target.value)} placeholder={setup.unsloth.key_set ? `Saved (${setup.unsloth.key_hint}) · leave empty to keep` : 'sk-unsloth-…'} /></label>
        <label>Model<input className="fx-input" value={form.unsloth.model} onChange={(e) => upd('unsloth', 'model', e.target.value)} placeholder="unsloth/gemma-4-E2B-it-GGUF" /></label>
        <h4 className="fx-h4">Groq</h4>
        <label>API key<input className="fx-input" type="password" autoComplete="off" value={form.groq.key} onChange={(e) => upd('groq', 'key', e.target.value)} placeholder={setup.groq.key_set ? `Saved (${setup.groq.key_hint}) · leave empty to keep` : 'gsk_… (console.groq.com → API Keys)'} /></label>
        <label>Model <small className="fx-muted">(empty = pick automatically{setup.groq.key_set ? ` · now ${setup.groq.model_in_use}` : ''})</small><input className="fx-input" value={form.groq.model} onChange={(e) => upd('groq', 'model', e.target.value)} placeholder="auto" /></label>
        <p className="fx-muted fx-small">Keys are stored on the server and never shown again. Everyone on the team uses these settings.</p>
        <div className="fx-row fx-between"><span /><button className="fx-btn fx-btn--primary" disabled={savingSet} onClick={saveSetup}>{savingSet ? <LoaderCircle size={14} className="fx-spin" /> : null} Save settings</button></div>
      </div>
    </div></div>}
    {logs && <div className="fx-overlay" onMouseDown={(e) => e.target === e.currentTarget && setLogs(null)}><div className="fx-modal fx-modal--wide"><header className="fx-modal-head"><h3>Logs · {logs.id}</h3><button className="fx-icon-btn" onClick={() => setLogs(null)}><X size={18} /></button></header><pre className="fx-logs">{logs.text || 'No output yet.'}</pre></div></div>}
  </div>
}

// ---------------- Workflow Orchestration ----------------
const STEP_INFO = {
  analyze: ['Requirement Analyst', 'Reads your brief, finds matching business domains (CRM, billing, ERP…), platform, currency and requested features. Pinned preferences and similar projects are added as context.'],
  architect: ['Solution Architect + Design Agent', 'Builds the data model (modules, fields, formulas, roll-ups, dashboards). Unsloth AI tailors it or designs one for new domains. Picks the stack and the look (preset or your reference image).'],
  build: ['Builder Agent', 'Assembles the full project: API (FastAPI or Express), JWT login, database (SQLite → PostgreSQL), professional UI, web scraper, demo data, Docker, CI and README.'],
  integrate: ['Integration Manager', 'Saves the project to the library, creates a version, records memory and who built it, and makes the ZIP available.'],
  test: ['Quality Agent', 'Parses every Python and JSON file and checks required files, Docker/CI, the UI bundle and blueprint validity. Run & verify then starts the app and tests it live.'],
}
export function WorkflowPage({ data, go }) {
  const [last, setLast] = useState(null)
  const latest = (data?.recent || []).find((p) => p.kind === 'studio')
  useEffect(() => { if (latest) req(`/api/studio/projects/${latest.history_id}`).then(setLast).catch(() => {}) }, [latest?.history_id, latest?.version])
  const live = data?.active_builds?.[0]; const idx = live ? data.stages.indexOf(live.stage) : -1
  return <div className="fx-page">
    <PageHead icon={Workflow} title="Workflow Orchestration" sub="How a prompt moves through the agents. Live when anyone on the team is building."><button className="fx-btn fx-btn--primary" onClick={() => go('studio', { fresh: Date.now() })}><Plus size={15} /> New build</button></PageHead>
    <div className="fx-split fx-split--wf">
      <Card title={live ? `Live: ${live.name}` : 'Pipeline'} sub={live ? `${live.kind === 'refine' ? 'Refinement' : 'New build'} · ${live.seconds}s` : 'Idle · waiting for the next build'}>
        <ol className="fx-wf">{(data?.stages || []).map((s, i) => { const st = live ? (i < idx ? 'done' : i === idx ? 'run' : 'queued') : 'idle'; return <li key={s} className={`fx-wf-${st}`}><span className="fx-wf-dot">{st === 'done' ? <CheckCircle2 size={16} /> : st === 'run' ? <LoaderCircle size={16} className="fx-spin" /> : i + 1}</span><div><b>{s[0].toUpperCase() + s.slice(1)} · {STEP_INFO[s][0]}</b><p>{STEP_INFO[s][1]}</p></div></li> })}</ol>
      </Card>
      <Card title="Last build trace" sub={last ? `${last.name} · v${last.version} · ${ago(last.updated_at)}` : 'No Studio build yet'}>
        {last ? <>
          <dl className="fx-dl fx-dl--2"><div><dt>Domains</dt><dd>{(last.domains || []).join(', ') || 'Custom'}</dd></div><div><dt>Platform</dt><dd>{last.platform}</dd></div><div><dt>Backend</dt><dd>{last.decision?.generated?.backend}</dd></div><div><dt>Database</dt><dd>{last.decision?.generated?.database}</dd></div><div><dt>Modules</dt><dd>{last.blueprint?.entities?.length}</dd></div><div><dt>Design</dt><dd>{last.blueprint?.design?.label}</dd></div></dl>
          <h4 className="fx-h4">Why this stack</h4><ul className="fx-why">{Object.entries(last.decision?.choices || {}).map(([k, v]) => <li key={k}><b>{k}</b><span>{v.name}</span><small>{v.why}</small></li>)}</ul>
          {last.tests?.checks?.length > 0 && <><h4 className="fx-h4">Checks</h4><ul className="fx-checks">{last.tests.checks.map((c, i) => <li key={i}>{c.status === 'passed' ? <CheckCircle2 size={14} className="fx-ok" /> : <X size={14} className="fx-bad" />}{c.name}</li>)}</ul></>}
          <button className="fx-link fx-mt" onClick={() => go('studio', { open: last.history_id })}>Open in Studio <ArrowRight size={14} /></button>
        </> : <Empty icon={Workflow} title="Nothing to trace yet" />}
      </Card>
    </div>
  </div>
}

// ---------------- Agent Activity ----------------
const ACTIONS = ['generated', 'refined', 'edited', 'ran', 'verified', 'downloaded', 'deleted', 'joined the team']
export function ActivityPage({ toast, mineId = '' }) {
  const [items, setItems] = useState([]); const [members, setMembers] = useState([]); const [pick, setWho] = useState(''); const who = mineId ? String(mineId) : pick; const [act, setAct] = useState(''); const [logins, setLogins] = useState(false)
  const load = useCallback(async () => {
    try { const [a, m] = await Promise.all([req(`/api/team/activity?limit=300${who ? `&user_id=${who}` : ''}${logins ? '&include_logins=true' : ''}`), req('/api/team/members')]); setItems(a.activity); setMembers(m.members) } catch (e) { toast(e.message, 'err') }
  }, [who, logins])
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t) }, [load])
  const list = items.filter((i) => !act || i.action === act)
  return <div className="fx-page">
    <PageHead icon={Activity} title="Agent Activity" sub="Who asked the agents to do what, with their prompt. Refreshes every 10 seconds.">
      <button className="fx-btn" onClick={() => saveFile('factory-activity.csv', toCSV(['When', 'Member', 'Action', 'Project', 'Detail'], list.map((i) => [i.created_at, i.user_name, i.action, i.project_name, i.detail])))}><Download size={15} /> Export CSV</button></PageHead>
    <Card pad={false}>
      <div className="fx-toolbar"><select className="fx-select" value={who} disabled={!!mineId} title={mineId ? 'My work is on: showing only your activity' : undefined} onChange={(e) => setWho(e.target.value)}><option value="">Everyone</option>{members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select>
        <div className="fx-chips"><button className={!act ? 'on' : ''} onClick={() => setAct('')}>All</button>{ACTIONS.map((a) => <button key={a} className={act === a ? 'on' : ''} onClick={() => setAct(a)}>{a}</button>)}</div>
        <label className="fx-check"><input type="checkbox" checked={logins} onChange={(e) => setLogins(e.target.checked)} /> Show logins</label></div>
      {list.length ? <ul className="fx-feed">{list.map((i) => <li key={i.id}><Avatar name={i.user_name} size={34} /><div><p><b>{i.user_name}</b> {i.action} {i.project_name && <b className="fx-brand-t">{i.project_name}</b>}</p>{i.detail && <small>“{i.detail}”</small>}</div><time title={fmtDate(i.created_at)}>{ago(i.created_at)}</time></li>)}</ul>
        : <Empty icon={Activity} title="No activity yet" body="Actions by team members appear here." />}
    </Card>
  </div>
}
