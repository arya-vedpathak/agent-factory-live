import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, BriefcaseBusiness, Check, CheckCircle2, Code2, Download, FileCode2, FolderKanban, ListChecks, LoaderCircle, MessageSquareText, Pencil, Play, ShieldCheck, Sparkles, X } from 'lucide-react'
import { Card, Empty, PageHead, Pill } from './ui'
import { download, req } from './api'

const EXAMPLES = [
  ['Operations', 'Build an inventory and order management platform for a growing retail business. Include SKU tracking, low-stock alerts, purchase orders, order fulfilment, supplier records and an operations dashboard.'],
  ['Customer experience', 'Build a customer support portal for a SaaS company. Include customer accounts, ticket intake, priority and status workflows, agent assignment, knowledge base and service performance reporting.'],
  ['Finance', 'Build an expense management and approval system for a 100-person company. Include employee submissions, receipt records, manager approvals, budget categories, audit history and finance reporting.'],
]
const STAGES = [['requirements', 'Discover', MessageSquareText], ['plan', 'Design', ListChecks], ['build', 'Build', Code2], ['test', 'Validate', ShieldCheck]]

function fromMemory(m) {
  const o = m.outcome || {}
  return { requirements: m.requirements || { project_name: m.project_name, summary: m.prompt }, plan: m.plan || {}, build: o.build || {}, tests: o.tests || {}, history_id: m.id,
    events: [m.requirements && { stage: 'requirements', status: 'completed' }, m.plan && { stage: 'plan', status: 'completed' }, o.build && { stage: 'build', status: o.build.status === 'success' ? 'completed' : 'failed' }, o.tests && { stage: 'test', status: o.tests.status === 'passed' ? 'completed' : 'failed' }].filter(Boolean) }
}

export default function Initiatives({ params, refresh, toast, onRun, onEdit }) {
  const [prompt, setPrompt] = useState(''); const [busy, setBusy] = useState(false); const [result, setResult] = useState(null); const [error, setError] = useState(''); const [step, setStep] = useState(0)
  const started = useRef(null)
  const run = async (text = prompt) => {
    if (text.trim().length < 8 || busy) return
    setBusy(true); setError(''); setResult(null); setStep(0)
    const tick = setInterval(() => setStep((s) => Math.min(3, s + 1)), 900)
    try { const r = await req('/api/generate', { method: 'POST', body: { prompt: text.trim() } }); setResult(r); toast(`“${r.requirements?.project_name}” delivered`); refresh() }
    catch (e) { setError(e.message) } finally { clearInterval(tick); setBusy(false) }
  }
  useEffect(() => {
    if (!params) return
    if (params.prompt && started.current !== params.prompt) { started.current = params.prompt; setPrompt(params.prompt); if (params.auto) run(params.prompt) }
    if (params.open) req('/api/memory').then((d) => { const m = d.memories.find((x) => x.id === params.open); if (m) { setPrompt(m.prompt || ''); setResult(fromMemory(m)) } }).catch((e) => setError(e.message))
  }, [params])
  const done = new Set((result?.events || []).filter((e) => ['completed', 'success', 'passed'].includes(e.status)).map((e) => e.stage))
  const pid = result?.build?.project_id
  const project = pid ? { project_id: pid, name: result.requirements?.project_name, history_id: result.history_id, on_disk: true, kind: 'initiative' } : null

  return <div className="fx-page">
    <PageHead icon={ListChecks} title="Initiatives" sub="The classic four-agent pipeline: a business brief becomes requirements, a delivery plan, a starter project and a quality report." />
    <div className="fx-split fx-split--intake">
      <Card title="What outcome are we solving for?" sub="Describe the business challenge, not the tech stack.">
        <textarea className="fx-textarea" rows={7} maxLength={4000} value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Example: Our operations team loses hours every week reconciling inventory across spreadsheets. We need one place to track stock, flag shortages and coordinate replenishment…" />
        <div className="fx-row fx-between"><span className="fx-muted fx-small">{prompt.length.toLocaleString()}/4,000</span><button className="fx-btn fx-btn--primary" disabled={busy || prompt.trim().length < 8} onClick={() => run()}>{busy ? <><LoaderCircle size={16} className="fx-spin" /> Factory working…</> : <>Launch delivery <ArrowUpRight size={16} /></>}</button></div>
        {error && <div className="fx-banner fx-banner--err"><X size={15} />{error}</div>}
      </Card>
      <Card title="Start from a scenario" sub="Pick one, then tailor it.">
        <div className="fx-examples">{EXAMPLES.map(([l, p], i) => <button key={l} className="fx-example" onClick={() => setPrompt(p)}><span className="fx-example-n">0{i + 1}</span><span><small>{l}</small><b>{p.split('. ')[0].replace('Build an ', '').replace('Build a ', '')}</b></span><ArrowUpRight size={15} /></button>)}</div>
        <p className="fx-muted fx-small fx-mt">Need a full-stack app with UI, login, database and deployment? Use <b>Studio</b> instead.</p>
      </Card>
    </div>

    <Card title="Delivery pipeline">
      <div className="fx-stages">{STAGES.map(([k, l, I], i) => { const ok = done.has(k); const now = busy && i === step; return <div key={k} className={`fx-stage ${ok ? 'ok' : ''} ${now ? 'now' : ''}`}><span className="fx-stage-ic">{ok ? <Check size={16} /> : now ? <LoaderCircle size={16} className="fx-spin" /> : <I size={16} />}</span><b>{l}</b>{i < 3 && <i />}</div> })}</div>
    </Card>

    {!result && !busy && <Card><Empty icon={Sparkles} title="Your delivery will appear here" body="Submit a business challenge above. The factory returns a requirement summary, a delivery plan, generated starter files and a quality report." /></Card>}
    {result && <>
      <div className="fx-outcome"><CheckCircle2 size={22} /><div><small>Delivery package created</small><h2>{result.requirements?.project_name}</h2><p>{result.requirements?.summary}</p></div>
        <div className="fx-head-actions">{project && <><button className="fx-btn" onClick={() => onRun(project)}><Play size={15} /> Run</button><button className="fx-btn" onClick={() => onEdit(project)}><Pencil size={15} /> Edit</button><button className="fx-btn fx-btn--primary" onClick={() => download(pid)}><Download size={15} /> Download</button></>}</div></div>
      <div className="fx-kpis fx-kpis--4">
        <div className="fx-kpi"><span>Planned work items</span><div><b>{result.plan?.tasks?.length || 0}</b></div></div>
        <div className="fx-kpi"><span>Project files</span><div><b>{result.build?.files?.length || 0}</b></div></div>
        <div className="fx-kpi"><span>Quality checks</span><div><b>{result.tests?.passed || 0}/{(result.tests?.passed || 0) + (result.tests?.failed || 0)}</b></div></div>
        <div className="fx-kpi"><span>Status</span><div><b className="fx-kpi-s">{result.tests?.status === 'passed' ? 'Validated' : 'Review'}</b></div></div>
      </div>
      <div className="fx-grid3">
        <Card title="What we understood" action={<BriefcaseBusiness size={17} className="fx-muted" />}><p className="fx-p">{result.requirements?.summary}</p><div className="fx-tags">{(result.requirements?.features || []).map((f, i) => <span key={i}><Check size={12} />{f}</span>)}</div></Card>
        <Card title="Work breakdown" action={<ListChecks size={17} className="fx-muted" />}><ol className="fx-ol">{(result.plan?.tasks || []).map((x, i) => <li key={i}>{typeof x === 'string' ? x : x.title || x.name || JSON.stringify(x)}</li>)}</ol></Card>
        <Card title="Quality report" action={<ShieldCheck size={17} className="fx-muted" />}><p className="fx-p">{result.tests?.message}</p><ul className="fx-checks">{(result.tests?.checks || []).map((c, i) => <li key={i}>{c.status === 'passed' ? <Check size={14} className="fx-ok" /> : <X size={14} className="fx-bad" />}{c.name}</li>)}</ul></Card>
      </div>
      <Card title="Generated files" sub={result.build?.message}><div className="fx-files">{(result.build?.files || []).map((f) => <span key={f}><FileCode2 size={13} />{f}</span>)}</div></Card>
    </>}
  </div>
}
