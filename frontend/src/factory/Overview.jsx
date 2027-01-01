import { useState } from 'react'
import { ArrowRight, Bot, CheckCircle2, CircleDashed, Download, ExternalLink, FolderKanban, LoaderCircle, MoreHorizontal, Pencil, Play, Plus, Rocket, Sparkles, Trash2, Wand2 } from 'lucide-react'
import { AreaChart, Card, Empty, Pill, Popover, Progress } from './ui'
import { ago, download } from './api'

export const PROJECT_TYPES = [
  { key: 'saas', label: 'Full-Stack SaaS', options: { platform: 'web' } },
  { key: 'web', label: 'Web Application', options: { platform: 'web' } },
  { key: 'mobile', label: 'Mobile App (PWA)', options: { platform: 'mobile' } },
  { key: 'desktop', label: 'Desktop App (PWA)', options: { platform: 'desktop' } },
  { key: 'python', label: 'Python API (FastAPI)', options: { backend: 'fastapi' } },
  { key: 'node', label: 'Node API (Express)', options: { backend: 'express' } },
  { key: 'starter', label: 'Starter Template', options: null },
]
const STAGE_LABEL = { analyze: 'Analyze', architect: 'Architect', build: 'Build', integrate: 'Integrate', test: 'Test' }
const CHAIN = ['Requirement Agent', 'Solution Architect', 'Builder Agent', 'Quality Agent', 'Output Manager']

function Kpi({ label, value, extra, tone }) {
  return <div className="fx-kpi"><span>{label}</span><div><b>{value}</b>{extra && <em className={`fx-kpi-x fx-kpi-x--${tone || 'ok'}`}>{extra}</em>}</div></div>
}

export function ProjectMenu({ p, go, onRun, onEdit, onDelete }) {
  return <Popover width={210} trigger={(t) => <button className="fx-icon-btn sm" onClick={t} aria-label="Project actions"><MoreHorizontal size={16} /></button>}>
    {p.kind === 'studio' && <button data-close className="fx-menu-item" onClick={() => go('studio', { open: p.history_id })}><Wand2 size={15} /> Open in Studio</button>}
    {p.kind !== 'studio' && <button data-close className="fx-menu-item" onClick={() => go('initiatives', { open: p.history_id })}><ExternalLink size={15} /> Open delivery</button>}
    <button data-close className="fx-menu-item" disabled={!p.on_disk} onClick={() => onRun(p)}><Play size={15} /> Run &amp; verify</button>
    <button data-close className="fx-menu-item" disabled={!p.on_disk} onClick={() => onEdit(p)}><Pencil size={15} /> Edit files</button>
    <button data-close className="fx-menu-item" disabled={!p.on_disk} onClick={() => download(p.project_id)}><Download size={15} /> Download ZIP</button>
    <div className="fx-menu-sep" />
    <button data-close className="fx-menu-item danger" onClick={() => onDelete(p)}><Trash2 size={15} /> Remove from history</button>
  </Popover>
}

export default function Overview({ data, go, onRun, onEdit, onDelete, user }) {
  const [idea, setIdea] = useState(''); const [name, setName] = useState(''); const [type, setType] = useState('saas')
  const t = data?.totals || {}
  const active = data?.active_builds || []
  const live = active[0]
  const stageIdx = live ? data.stages.indexOf(live.stage) : -1
  const hasBuilds = (t.projects || 0) > 0
  const start = () => {
    if (idea.trim().length < 8) return
    const pt = PROJECT_TYPES.find((x) => x.key === type)
    if (!pt.options) go('initiatives', { prompt: idea.trim(), auto: true })
    else go('studio', { initial: { key: Date.now().toString(), prompt: idea.trim(), options: { ...pt.options, app_name: name.trim() }, autoGenerate: true } })
  }
  const agents = (data?.agents || []).slice(0, 6)
  const labels = (data?.series?.days || []).map((d) => new Date(d + 'T00:00').toLocaleDateString(undefined, { day: '2-digit', month: 'short' }))

  return <div className="fx-page">
    <section className="fx-hero">
      <div className="fx-hero-top"><div><span className="fx-eyebrow">Project creation</span><h1>Build smarter. Orchestrate everything.</h1><p>Turn your ideas into structured, tested and deliverable software through intelligent AI agents.</p></div>
        <button className="fx-btn fx-btn--primary" onClick={() => go('studio', { fresh: Date.now() })}><Plus size={16} /> New Project</button></div>
      <form className="fx-create" onSubmit={(e) => { e.preventDefault(); start() }}>
        <input className="fx-create-idea" value={idea} onChange={(e) => setIdea(e.target.value)} placeholder="Describe your application idea…" aria-label="Describe your application idea" />
        <input className="fx-create-name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Project name" aria-label="Project name" />
        <label className="fx-create-type"><span>Project type</span><select value={type} onChange={(e) => setType(e.target.value)}>{PROJECT_TYPES.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}</select></label>
        <button className="fx-btn fx-btn--primary fx-btn--lg" disabled={idea.trim().length < 8}><Rocket size={16} /> Start Building</button>
      </form>
    </section>

    <div className="fx-kpis">
      <Kpi label="Total Projects" value={t.projects ?? '—'} extra={t.new_this_week ? `+${t.new_this_week} this week` : null} />
      <Kpi label="Active Agents" value={t.agents ?? '—'} extra={t.agents_busy ? `${t.agents_busy} Running` : 'Ready'} tone={t.agents_busy ? 'ok' : 'idle'} />
      <Kpi label="Build Success" value={t.projects ? `${t.success_rate}%` : '—'} />
      <Kpi label="Checks Passed" value={t.checks_total ? `${t.check_rate}%` : '—'} extra={t.checks_total ? `${t.checks_passed}/${t.checks_total}` : null} tone="idle" />
      <Kpi label="Apps Running" value={t.running_apps ?? '—'} extra={t.active_builds ? `${t.active_builds} building` : null} />
      <Kpi label="Completed Deliverables" value={t.deliverables ?? '—'} />
    </div>

    <div className="fx-split">
      <Card title="Workflow orchestration" sub={live ? `Building “${live.name}” · ${live.seconds}s` : hasBuilds ? 'Last run completed · every build passes through these agents' : 'Start a project to see the agents at work'} action={<button className="fx-link" onClick={() => go('workflow')}>Details <ArrowRight size={14} /></button>}>
        <div className="fx-chain">{CHAIN.map((c, i) => <span key={c}>{c}{i < CHAIN.length - 1 && <ArrowRight size={13} />}</span>)}</div>
        <div className="fx-flow">{data?.stages?.map((s, i) => {
          const st = live ? (i < stageIdx ? 'done' : i === stageIdx ? 'run' : 'queued') : hasBuilds ? 'done' : 'idle'
          return <div className="fx-flow-step" key={s}>{i > 0 && <span className={`fx-flow-line ${st === 'done' || st === 'run' ? 'on' : ''}`} />}
            <div className={`fx-node fx-node--${st}`}><b>{STAGE_LABEL[s].toUpperCase()}</b><span>{st === 'done' ? <><CheckCircle2 size={11} /> Completed</> : st === 'run' ? <><LoaderCircle size={11} className="fx-spin" /> Running</> : st === 'queued' ? <><CircleDashed size={11} /> Queued</> : 'Idle'}</span></div></div>
        })}</div>
        {(live || data?.recent?.[0]) && (() => { const r = data.recent[0]; return <div className="fx-last">
          <div><span>{live ? 'Building' : 'Last project'}</span><b>{live ? live.name : r.name}</b></div>
          <div><span>Stage</span><b>{live ? STAGE_LABEL[live.stage] : r.stage}</b></div>
          <div><span>Checks</span><b>{live ? '—' : r.checks}</b></div>
          <div><span>{live ? 'Elapsed' : 'Updated'}</span><b>{live ? `${live.seconds}s` : ago(r.updated_at)}</b></div></div> })()}
      </Card>
      <Card title="AI agent monitoring" action={<button className="fx-link" onClick={() => go('monitoring')}>Monitor <ArrowRight size={14} /></button>}>
        <div className="fx-agent-grid">{agents.map((a) => <div className="fx-agent" key={a.key}>
          <div className="fx-agent-top"><b>{a.name}</b><span className="fx-agent-pct">{a.progress}%</span></div>
          <Pill>{a.status === 'completed' ? 'Completed' : a.status === 'running' ? 'Running' : a.status === 'queued' ? 'Queued' : 'Idle'}</Pill>
          <Progress value={a.progress} tone={a.status === 'running' ? 'brand' : a.status === 'completed' ? 'ok' : 'idle'} />
          <p>{a.role.split(/[.:]/)[0]}</p></div>)}
          {!agents.length && <Empty icon={Bot} title="Loading agents…" />}</div>
      </Card>
    </div>

    <div className="fx-split fx-split--wide">
      <Card title="Execution activity" sub="Last 14 days" action={<div className="fx-legend"><span><i style={{ background: '#22b8cf' }} />Builds</span><span><i style={{ background: '#7356f9' }} />Refinements</span><span><i style={{ background: '#34d399' }} />Runs</span></div>}>
        {data ? <AreaChart labels={labels} series={[{ name: 'Builds', color: '#22b8cf', values: data.series.generated }, { name: 'Refinements', color: '#7356f9', values: data.series.refined }, { name: 'Runs', color: '#34d399', values: data.series.runs }]} /> : <div className="fx-skel" />}
      </Card>
      <Card title="Recent project activity" pad={false} action={<button className="fx-link" onClick={() => go('library')}>All projects <ArrowRight size={14} /></button>}>
        {data?.recent?.length ? <div className="fx-table-wrap"><table className="fx-table">
          <thead><tr><th>Project</th><th>Pipeline stage</th><th>Active agent</th><th>Status</th><th>Updated</th><th /></tr></thead>
          <tbody>{data.recent.slice(0, 6).map((p) => <tr key={p.history_id}>
            <td><button className="fx-proj" onClick={() => go(p.kind === 'studio' ? 'studio' : 'initiatives', { open: p.history_id })}><span className={`fx-proj-ic fx-proj-ic--${p.kind}`}>{p.kind === 'studio' ? <Sparkles size={13} /> : <FolderKanban size={13} />}</span><span><b>{p.name}</b><small>{p.kind === 'studio' ? `v${p.version} · ${p.backend === 'express' ? 'Node' : p.backend === 'fastapi' ? 'Python' : 'App'}` : 'Starter template'} · {p.created_by}</small></span></button></td>
            <td>{p.stage}</td><td>{p.agent}</td><td><Pill>{p.status}</Pill></td><td className="fx-muted">{ago(p.updated_at)}</td>
            <td className="fx-right"><ProjectMenu p={p} go={go} onRun={onRun} onEdit={onEdit} onDelete={onDelete} /></td></tr>)}</tbody></table></div>
          : <Empty icon={FolderKanban} title={data ? 'No projects yet' : 'Loading…'} body={data ? 'Describe an idea above and press Start Building.' : null} />}
      </Card>
    </div>
  </div>
}
