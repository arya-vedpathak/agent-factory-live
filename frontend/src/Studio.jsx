import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  X, Sparkles, Monitor, Tablet, Smartphone, AppWindow, Code2, Layers, ShieldCheck, Download, Brain, Plus, Trash2,
  LoaderCircle, Wand2, Rocket, Check, AlertTriangle, FileCode2, FolderTree, RefreshCw, Cpu, Palette, ImagePlus, Play, Activity, TerminalSquare
} from 'lucide-react'
import { RunView } from './Run.jsx'
import { tokenUrl } from './team.js'
import { analyzeImage } from './designFromImage.js'
import './Studio.css'

const DEVICES = [
  { key: 'desktop', label: 'Desktop', icon: Monitor, w: 1280, h: 800 },
  { key: 'tablet', label: 'Tablet', icon: Tablet, w: 820, h: 1040 },
  { key: 'phone', label: 'Phone', icon: Smartphone, w: 390, h: 780 },
  { key: 'app', label: 'Desktop app', icon: AppWindow, w: 1180, h: 740 },
]
const EXAMPLES = [
  'Agentic Landing Page & Conversion Optimization Engine: site crawling, funnel analysis, page variants, A/B tests, lead quality and attribution',
  'Billing and invoicing system with GST, payments and expenses',
  'Real estate / property management with tenants, leases and rent collection',
  'LMS with courses, lessons, students, assignments and progress',
  'CRM with companies, contacts, deals pipeline and follow-ups',
  'SaaS admin: organizations, plans, subscriptions, API keys and tickets',
  'ERP for a small manufacturer: sales, purchase, inventory, HR, expenses',
]

async function call(api, path, method = 'GET', body) {
  const res = await fetch(`${api}/api/studio${path}`, { method, headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined })
  let data = null
  try { data = await res.json() } catch { /* not json */ }
  if (!res.ok) throw new Error((data && (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))) || `Request failed (${res.status})`)
  return data
}

function DeviceFrame({ device, html, name }) {
  const wrap = useRef(null)
  const [scale, setScale] = useState(1)
  const d = DEVICES.find((x) => x.key === device) || DEVICES[0]
  useEffect(() => {
    const el = wrap.current
    if (!el) return
    const fit = () => setScale(Math.min(1, (el.clientWidth - 24) / (d.w + (device === 'phone' ? 28 : 0))))
    fit()
    const ro = new ResizeObserver(fit)
    ro.observe(el)
    return () => ro.disconnect()
  }, [d.w, device])
  const chromeH = device === 'desktop' ? 38 : device === 'app' ? 36 : 0
  const bezel = device === 'phone' ? 14 : device === 'tablet' ? 12 : 0
  const outerW = d.w + bezel * 2
  const outerH = d.h + chromeH + bezel * 2
  return (
    <div className="st-stage" ref={wrap} style={{ height: outerH * scale + 24 }}>
      <div className={`st-device st-device--${device}`} style={{ width: outerW, height: outerH, transform: `scale(${scale})`, transformOrigin: 'top center' }}>
        {device === 'desktop' && <div className="st-chrome"><i /><i /><i /><span>https://app.yourcompany.com</span></div>}
        {device === 'app' && <div className="st-chrome st-chrome--app"><i /><i /><i /><span>{name}</span></div>}
        {device === 'phone' && <div className="st-notch" />}
        <iframe title="Live preview" sandbox="allow-scripts allow-modals allow-forms" srcDoc={html} style={{ width: d.w, height: d.h }} />
      </div>
    </div>
  )
}

function CodeBrowser({ files, loading }) {
  const [sel, setSel] = useState('')
  const sorted = useMemo(() => [...files].sort((a, b) => a.path.localeCompare(b.path)), [files])
  useEffect(() => { if (sorted.length && !sorted.some((f) => f.path === sel)) setSel((sorted.find((f) => f.path === 'README.md') || sorted[0]).path) }, [sorted])
  const file = sorted.find((f) => f.path === sel)
  if (loading) return <div className="st-empty"><LoaderCircle className="st-spin" size={18} /> Loading files…</div>
  if (!sorted.length) return <div className="st-empty">Generate the project to browse its code.</div>
  return (
    <div className="st-code">
      <ul className="st-tree" aria-label="Project files">
        {sorted.map((f) => <li key={f.path}><button className={f.path === sel ? 'on' : ''} onClick={() => setSel(f.path)}><FileCode2 size={13} />{f.path}</button></li>)}
      </ul>
      <div className="st-viewer"><div className="st-viewer-head">{sel}<span>{file ? `${file.content.split('\n').length} lines` : ''}</span></div><pre><code>{file ? (file.content.length > 120000 ? file.content.slice(0, 120000) + '\n… (truncated)' : file.content) : ''}</code></pre></div>
    </div>
  )
}

function StackView({ decision }) {
  if (!decision) return <div className="st-empty">The technology decision appears once a preview is ready.</div>
  const rec = decision.recommended, gen = decision.generated, an = decision.analysis
  return (
    <div className="st-stack">
      {an && <div className="st-card st-analysis"><h4>Requirement analysis</h4>
        <p className="st-muted">{an.summary} Audience: {an.audience} · Scale: {an.scale}{an.pricing ? ` · Pricing: ${an.pricing}` : ''}</p>
        {an.capabilities.length ? <ul>{an.capabilities.map((c) => <li key={c.key}><b>{c.label}</b><small>from “{c.evidence}”</small><span>{c.means}</span></li>)}</ul> : <p className="st-muted">No special capabilities detected: a standard business app with dashboard, modules, reports and scraper.</p>}
        {an.integrations.length > 0 && <p className="st-muted">Integrations mentioned: {an.integrations.join(', ')}</p>}</div>}
      <div className="st-cols">
        <div className="st-card"><h4>Recommended for this product</h4><dl><dt>Backend</dt><dd>{rec.backend}</dd><dt>Frontend</dt><dd>{rec.frontend}</dd><dt>Database</dt><dd>{rec.database}</dd></dl><p>{rec.platform}</p></div>
        <div className="st-card st-card--gen"><h4>Generated in your ZIP</h4><dl><dt>Backend</dt><dd>{gen.backend}</dd><dt>Frontend</dt><dd>{gen.frontend}</dd><dt>Database</dt><dd>{gen.database}</dd><dt>Platform</dt><dd>{gen.platform}</dd></dl></div>
      </div>
      <div className="st-card"><h4>Why these choices</h4>
        {Object.entries(decision.choices).map(([k, v]) => <div className="st-why" key={k}><b>{k}</b><span>{v.name}</span><small>{v.why}</small></div>)}
        {decision.notes?.map((n, i) => <p className="st-note" key={i}>{n}</p>)}
      </div>
    </div>
  )
}

export default function StudioPanel({ api, onClose, embedded = false, initial = null, openHistoryId = null, onBuilt }) {
  const [prompt, setPrompt] = useState('')
  const [options, setOptions] = useState({ platform: 'auto', backend: 'auto', domains: [], currency: '', color: '', app_name: '', use_ai: true, demo_data: true, design: 'auto', design_ref: null, design_tweaks: {} })
  const [catalog, setCatalog] = useState(null)
  const [aiStatus, setAiStatus] = useState(null)
  const [detected, setDetected] = useState(null)
  const [preview, setPreview] = useState(null)
  const [previewBusy, setPreviewBusy] = useState(false)
  const [tab, setTab] = useState('preview')
  const [device, setDevice] = useState('desktop')
  const [result, setResult] = useState(null)
  const [files, setFiles] = useState([])
  const [filesLoading, setFilesLoading] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [facts, setFacts] = useState([])
  const [factText, setFactText] = useState('')
  const [factScope, setFactScope] = useState('global')
  const [similar, setSimilar] = useState([])
  const [refineText, setRefineText] = useState('')
  const [refineBusy, setRefineBusy] = useState(false)
  const [note, setNote] = useState('')
  const [open, setOpen] = useState({ options: true, design: true, memory: true })
  const [refThumb, setRefThumb] = useState('')
  const [refError, setRefError] = useState('')
  const [refBusy, setRefBusy] = useState(false)
  const seq = useRef(0)

  const set = (k, v) => setOptions((o) => ({ ...o, [k]: v }))
  const setTweak = (k, v) => setOptions((o) => { const t = { ...o.design_tweaks }; if (v) t[k] = v; else delete t[k]; return { ...o, design_tweaks: t } })
  async function useReference(file) {
    if (!file) return
    setRefBusy(true); setRefError('')
    try {
      const { ref, thumb } = await analyzeImage(file)
      setRefThumb(thumb); setOptions((o) => ({ ...o, design: 'reference', design_ref: ref }))
    } catch (e) { setRefError(e.message) }
    setRefBusy(false)
  }
  function clearReference() { setRefThumb(''); setRefError(''); setOptions((o) => ({ ...o, design: o.design === 'reference' ? 'auto' : o.design, design_ref: null })) }
  function onPasteImage(e) {
    const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith('image/'))
    if (item) { e.preventDefault(); useReference(item.getAsFile()) }
  }
  const loadFacts = useCallback(async () => { try { setFacts((await call(api, `/memory${result ? `?history_id=${result.history_id}` : ''}`)).facts) } catch { /* ignore */ } }, [api, result])
  useEffect(() => { call(api, '/domains').then(setCatalog).catch(() => setCatalog(null)); call(api, '/health').then((h) => setAiStatus(h.ai)).catch(() => {}) }, [api])
  useEffect(() => { loadFacts() }, [loadFacts])

  // Live analysis + preview while typing / changing options (debounced, newest request wins).
  useEffect(() => {
    if (result && result.locked) return
    const ready = prompt.trim().length >= 8 || options.domains.length > 0
    if (!ready) { setPreview(null); setDetected(null); return }
    const id = ++seq.current
    const t = setTimeout(async () => {
      setPreviewBusy(true)
      try {
        const body = { prompt: prompt.trim().length >= 3 ? prompt : 'Business app', options, history_id: result?.history_id }
        const [a, p] = await Promise.all([call(api, '/analyze', 'POST', body), call(api, '/preview', 'POST', body)])
        if (id !== seq.current) return
        setDetected(a); setSimilar(a.memory.similar); setPreview(p); setError('')
      } catch (e) { if (id === seq.current) setError(e.message) } finally { if (id === seq.current) setPreviewBusy(false) }
    }, 650)
    return () => clearTimeout(t)
  }, [api, prompt, JSON.stringify(options)])

  async function generate(p = prompt, o = options) {
    setBusy(true); setError(''); setNote('')
    try {
      const r = await call(api, '/generate', 'POST', { prompt: p, options: o })
      onBuilt?.(r)
      setResult(r); setTab('code'); await loadFiles(r.history_id)
      setNote(r.ai?.used ? 'Built with Unsloth AI + tested blueprints.' : r.ai?.error ? `Built with tested blueprints (AI step skipped: ${r.ai.error}).` : 'Built from tested blueprints.')
      setPreview((p) => ({ ...(p || {}), blueprint: r.blueprint, decision: r.decision, domains: r.domains }))
      const html = await fetch(`${api}/api/studio/projects/${r.history_id}/preview`).then((x) => x.text())
      setPreview((p) => ({ ...p, html }))
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  async function loadFiles(hid) {
    setFilesLoading(true)
    try { const r = await fetch(`${api}/api/projects/${hid}/files`).then((x) => x.json()); setFiles(r.files || []); return r.files || [] } catch { setFiles([]); return [] } finally { setFilesLoading(false) }
  }
  async function refine() {
    if (!result) return
    setRefineBusy(true); setError(''); setNote('')
    try {
      const r = await call(api, `/projects/${result.history_id}/refine`, 'POST', { instruction: refineText, use_ai: options.use_ai })
      setResult(r); setRefineText(''); onBuilt?.(r); await loadFiles(r.history_id)
      const html = await fetch(`${api}/api/studio/projects/${r.history_id}/preview`).then((x) => x.text())
      setPreview((p) => ({ ...p, html, blueprint: r.blueprint, decision: r.decision }))
      setNote(`Version ${r.version} built. ${r.changes?.ops?.length || 0} change(s) applied.`); setTab('preview')
    } catch (e) { setError(e.message) } finally { setRefineBusy(false) }
  }
  async function addFact() {
    if (factText.trim().length < 3) return
    try { await call(api, '/memory/facts', 'POST', { text: factText, scope: factScope, history_id: result?.history_id }); setFactText(''); loadFacts() } catch (e) { setError(e.message) }
  }
  async function testAi() {
    setAiStatus((s) => ({ ...s, testing: true }))
    try { const r = await call(api, '/llm-check'); setAiStatus(r) } catch (e) { setAiStatus({ configured: false, error: e.message }) }
  }
  // Started from the Overview "Start building" bar, or opened from the project library.
  const started = useRef('')
  useEffect(() => {
    if (!initial?.prompt || started.current === initial.key) return
    started.current = initial.key
    const o = { ...options, ...(initial.options || {}) }
    setPrompt(initial.prompt); setOptions(o); setResult(null); setFiles([])
    if (initial.autoGenerate && initial.prompt.trim().length >= 8) generate(initial.prompt, o)
  }, [initial])
  useEffect(() => {
    if (!openHistoryId) return
    let live = true
    ;(async () => {
      try {
        const p = await call(api, `/projects/${openHistoryId}`)
        if (!live) return
        setPrompt(p.prompt || ''); if (p.options) setOptions((o) => ({ ...o, ...p.options }))
        const r = { history_id: p.history_id, project_id: p.project_id, version: p.version, blueprint: p.blueprint, decision: p.decision, domains: p.domains || [], ai: {}, locked: true,
          tests: p.tests || { status: 'passed', message: 'Saved project.', checks: [] }, files: [] }
        setResult(r); setTab('preview')
        const fl = await loadFiles(p.history_id); if (live) setResult((x) => (x ? { ...x, files: fl.map((y) => y.path) } : x))
        const html = await fetch(`${api}/api/studio/projects/${p.history_id}/preview`).then((x) => x.text())
        setPreview({ html, blueprint: p.blueprint, decision: p.decision, domains: p.domains })
      } catch (e) { setError(e.message) }
    })()
    return () => { live = false }
  }, [openHistoryId])
  function newProject() { setResult(null); setFiles([]); setPreview(null); setPrompt(''); setNote(''); setError(''); setTab('preview') }
  const toggleDomain = (k) => set('domains', options.domains.includes(k) ? options.domains.filter((x) => x !== k) : [...options.domains, k].slice(-3))

  const bp = preview?.blueprint
  return (
    <div className={`st-overlay ${embedded ? 'st-embedded' : ''}`} role={embedded ? 'region' : 'dialog'} aria-label="Studio">
      <header className="st-top">
        <div className="st-title"><Sparkles size={19} /><b>Parivestra AgentFactory</b><span className="st-studio-pill">Studio</span><span className="st-system"><i /> System Online</span><span className={`st-ai-pill ${aiStatus?.reachable ? 'is-on' : ''}`}><i /> AI Engine: {aiStatus?.reachable ? 'Connected' : aiStatus?.configured ? 'Configured' : 'Checking'}</span></div>
        <div className="st-top-actions">
          {result && <button className="st-btn" onClick={newProject}><Plus size={14} /> New Project</button>}
          {result && <a className="st-btn" href={tokenUrl(`${api}/api/download/${result.project_id}`)}><Download size={14} /> Download ZIP</a>}
          <button className="st-run-top" disabled={!result} onClick={() => setTab('run')}><Play size={15} fill="currentColor" /> Run Project</button>
          {!embedded && <button className="st-icon" onClick={onClose} aria-label="Close Studio"><X size={18} /></button>}
        </div>
      </header>
      <div className="st-body">
        <aside className="st-left">
          <div className="st-breadcrumb"><span>Studio</span><b>/</b><strong>{result?.blueprint?.name || 'New Project'}</strong></div>
          <div className="st-chat-intro"><div className="st-bot-avatar"><Sparkles size={19} /></div><div><b>What would you like to build?</b><p>Describe your software in detail. The AI will understand the requirements and plan the application automatically.</p></div></div>
          <label className="st-label" htmlFor="st-prompt">PROJECT REQUIREMENTS</label>
          <textarea id="st-prompt" className="st-prompt-input" value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={8} placeholder="Build a complete business management platform with user authentication, dashboard, customer management, payments, reports and admin controls…" />
          <div className="st-prompt-hint"><span>Be as detailed as you need.</span><span>{prompt.length} characters</span></div>
          {detected && <div className="st-understood"><div className="st-understood-head"><Check size={14} /> AI requirement understanding</div><p>{detected.analysis?.summary || 'Your requirements are being analyzed.'}</p>{detected.analysis?.capabilities?.length > 0 && <div className="st-caps">{detected.analysis.capabilities.slice(0, 8).map((c) => <span key={c.key} className="st-cap">{c.label}</span>)}</div>}</div>}
          <div className="st-ai-note"><Cpu size={15} /><span><b>Automatic project planning</b><small>Architecture, technology and modules are selected from your prompt.</small></span></div>
          <button className="st-primary" onClick={() => generate()} disabled={busy || prompt.trim().length < 8}>{busy ? <><LoaderCircle className="st-spin" size={16} /> Building project…</> : <><Rocket size={16} /> {result ? 'Rebuild Project' : 'Generate Project'}</>}</button>
          <div className="st-left-foot"><span><ShieldCheck size={13} /> Your existing project settings are handled automatically</span></div>
          {error && <p className="st-error"><AlertTriangle size={14} /> {error}</p>}
          {note && <p className="st-ok"><Check size={14} /> {note}</p>}
        </aside>

        <section className="st-right">
          <div className="st-tabs" role="tablist">
            {[['preview', 'Live Preview', Monitor], ['code', 'Code', Code2], ['stack', 'Architecture', Layers], ['workflow', 'Workflow', Activity], ['checks', 'Tests', ShieldCheck], ['run', 'Terminal / Run', TerminalSquare]].map(([k, l, I]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}><I size={14} /> {l}</button>)}
            <span className="st-spacer" />
            {previewBusy && <span className="st-muted"><LoaderCircle className="st-spin" size={13} /> updating</span>}
            {tab === 'preview' && <div className="st-devices">{DEVICES.map((d) => <button key={d.key} className={device === d.key ? 'on' : ''} onClick={() => setDevice(d.key)} title={d.label}><d.icon size={15} /><span>{d.label}</span></button>)}</div>}
          </div>

          <div className="st-pane">
            {tab === 'preview' && (preview?.html ? <DeviceFrame device={device} html={preview.html} name={bp?.name || 'App'} /> : <div className="st-empty"><Wand2 size={22} /><p>Describe your software on the left — a live, clickable preview appears here as you type.</p></div>)}
            {tab === 'code' && (result ? <CodeBrowser files={files} loading={filesLoading} /> : bp ? <div className="st-code"><div className="st-viewer"><div className="st-viewer-head">blueprint.json<span>preview of the data model — generate to get every file</span></div><pre><code>{JSON.stringify(bp, null, 2)}</code></pre></div></div> : <div className="st-empty">Nothing to show yet.</div>)}
            {tab === 'run' && <RunView api={api} projectId={result?.project_id} />}
            {tab === 'workflow' && <div className="st-workflow"><h3>Project workflow</h3><p className="st-muted">Requirements and capabilities detected from your prompt.</p>{(detected?.analysis?.capabilities || preview?.decision?.analysis?.capabilities || []).length ? (detected?.analysis?.capabilities || preview?.decision?.analysis?.capabilities || []).map((c, i) => <div className="st-workflow-row" key={c.key || i}><span>{i + 1}</span><div><b>{c.label}</b><small>{c.means}</small></div><Check size={15} className="ok" /></div>) : <div className="st-empty">Describe your project to see its planned capabilities here.</div>}</div>}
            {tab === 'stack' && <StackView decision={result?.decision || preview?.decision} />}
            {tab === 'checks' && (result ? <div className="st-checks"><p className={`st-verdict ${result.tests.status}`}>{result.tests.message}</p>{result.tests.checks.map((c, i) => <div key={i} className="st-check-row">{c.status === 'passed' ? <Check size={14} className="ok" /> : <AlertTriangle size={14} className="bad" />}{c.name}</div>)}
              <h4>Run it</h4><pre className="st-run"><code>{result.decision.generated.backend_key === 'express' ? 'cd <project>\nnpm install\nnpm start        # http://localhost:3000\nnpm test' : 'cd <project>\npip install -r requirements.txt\nuvicorn main:app --reload   # http://localhost:8000\npytest -q'}{'\n\n# or with PostgreSQL:\ncp .env.example .env && docker compose up --build'}</code></pre>
              <p className="st-muted">Default login: admin@example.com / admin123 — change <code>ADMIN_PASSWORD</code> and <code>SECRET_KEY</code> in <code>.env</code> before going live.</p></div> : <div className="st-empty">Generate the project to see its checks.</div>)}
          </div>

          <div className="st-bottom-grid">
            <section className="st-bottom-card"><div className="st-bottom-head"><b><Layers size={15} /> Project Overview</b><span className={result ? 'st-status-ready' : 'st-status-idle'}>{result ? 'Generated' : 'Waiting for prompt'}</span></div><div className="st-overview-body"><strong>{result?.blueprint?.name || 'Your project workspace'}</strong><p>{result ? `${result.blueprint?.entities?.length || 0} modules · ${result.files?.length || files.length} files · Version ${result.version}` : 'Your project structure and generated modules will appear here.'}</p></div></section>
            <section className="st-bottom-card"><div className="st-bottom-head"><b><TerminalSquare size={15} /> Build Console</b><span>{busy ? 'Working' : result ? 'Build complete' : 'Ready'}</span></div><div className="st-console-lines"><p><i /> {busy ? 'Generating project from your requirements…' : result ? (note || 'Project generated. Review the preview and tests.') : 'Waiting for project generation…'}</p>{error && <p className="st-console-error">{error}</p>}{result?.tests?.message && <p className="st-console-success">{result.tests.message}</p>}</div></section>
            <section className="st-bottom-card st-project-status"><div className="st-bottom-head"><b><ShieldCheck size={15} /> Project Status</b><span className={result ? 'st-status-ready' : 'st-status-idle'}>{result ? 'Ready to run' : 'Not generated'}</span></div><div className="st-status-body"><div className={`st-status-icon ${result ? 'ready' : ''}`}>{result ? <Check size={23} /> : <Rocket size={21} />}</div><div><strong>{result ? 'Project generated' : 'Start building'}</strong><p>{result ? 'Run your application or inspect its code.' : 'Enter your requirements and generate your project.'}</p></div></div><button className="st-bottom-run" disabled={!result} onClick={() => setTab('run')}><Play size={14} fill="currentColor" /> Run Project</button></section>
          </div>

          {result && (
            <div className="st-refine">
              <div className="st-ver">Version {result.version} · {result.blueprint.entities.length} modules · {result.files.length} files{result.ai?.used ? ' · AI-tailored' : ''}</div>
              <div className="st-refine-row">
                <input value={refineText} onChange={(e) => setRefineText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && refineText.trim().length > 4 && refine()} placeholder="Ask for a change: “add a gst_number field to customers”, “add a vendors module”, “rename the app to Acme”…" />
                <button className="st-btn st-btn--solid" onClick={refine} disabled={refineBusy || refineText.trim().length < 5}>{refineBusy ? <LoaderCircle className="st-spin" size={14} /> : <RefreshCw size={14} />} Apply</button>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
