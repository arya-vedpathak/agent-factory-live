import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, Check, Copy, ExternalLink, LoaderCircle, Monitor, Play, ShieldCheck, Smartphone, Square, Tablet, X } from 'lucide-react'
import './Team.css'
import { tokenUrl } from './team.js'

const SIZES = [['desktop', 'Desktop', Monitor, '100%'], ['tablet', 'Tablet', Tablet, '820px'], ['phone', 'Phone', Smartphone, '390px']]

async function call(api, path, method = 'GET') {
  const res = await fetch(`${api}/api/studio/runs/${encodeURIComponent(path)}`, { method })
  let data = null
  try { data = await res.json() } catch { /* not json */ }
  if (!res.ok) throw new Error((data && (typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail))) || `Request failed (${res.status})`)
  return data
}

const LABEL = { stopped: 'Not running', installing: 'Installing packages…', starting: 'Starting…', running: 'Running', failed: 'Failed', finished: 'Finished' }

// Starts the generated project on this machine, shows it live and checks that it really works.
export function RunView({ api, projectId }) {
  const [run, setRun] = useState(null)
  const [logs, setLogs] = useState('')
  const [verify, setVerify] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [size, setSize] = useState('desktop')
  const [copied, setCopied] = useState('')
  const alive = useRef(true)

  const refresh = useCallback(async () => {
    if (!projectId) return
    try {
      const r = await call(api, projectId)
      if (!alive.current) return
      setRun(r)
      if (['installing', 'starting', 'failed', 'finished'].includes(r.status)) {
        const l = await call(api, `${projectId}/logs`)
        if (alive.current) setLogs(l.logs || '')
      }
    } catch (e) { if (alive.current) setError(e.message) }
  }, [api, projectId])

  useEffect(() => {
    alive.current = true
    setRun(null); setVerify(null); setError(''); setLogs('')
    refresh()
    const t = setInterval(refresh, 2000)
    return () => { alive.current = false; clearInterval(t) }
  }, [refresh])

  async function act(kind) {
    setBusy(true); setError('')
    try {
      if (kind === 'verify') setVerify(await call(api, `${projectId}/verify`, 'POST'))
      else { setVerify(null); setRun(await call(api, `${projectId}/${kind}`, 'POST')) }
    } catch (e) { setError(e.message) }
    setBusy(false)
    refresh()
  }
  function copy(text, key) {
    try { navigator.clipboard.writeText(text); setCopied(key); setTimeout(() => setCopied(''), 1200) } catch { /* clipboard blocked */ }
  }

  if (!projectId) return <div className="tm-empty">Generate the project first, then you can run it here.</div>
  if (run?.live) return <LiveRun api={api} projectId={projectId} previewPath={run.preview_url} />
  const status = run?.status || 'stopped'
  const working = status === 'installing' || status === 'starting'
  const isScript = run?.kind === 'script'
  return (
    <div className="rn">
      <div className="rn-bar">
        <span className={`rn-pill rn-pill--${status}`}>{working && <LoaderCircle size={12} className="tm-spin" />}{LABEL[status] || status}</span>
        {run?.kind && <span className="tm-muted">{run.kind === 'fastapi' ? 'Python · FastAPI' : run.kind === 'express' ? 'Node.js · Express' : 'Python script'}</span>}
        <span className="tm-spacer" />
        {(status === 'stopped' || status === 'failed' || status === 'finished') && <button className="tm-btn tm-btn--solid" disabled={busy} onClick={() => act('start')}><Play size={13} /> {status === 'stopped' ? 'Run project' : 'Run again'}</button>}
        {(status === 'running' || working) && <button className="tm-btn" disabled={busy} onClick={() => act('stop')}><Square size={13} /> Stop</button>}
        {status === 'running' && !isScript && <button className="tm-btn" disabled={busy} onClick={() => act('verify')}>{busy ? <LoaderCircle size={13} className="tm-spin" /> : <ShieldCheck size={13} />} Verify it works</button>}
        {status === 'running' && run?.url && <a className="tm-btn" href={run.url} target="_blank" rel="noreferrer"><ExternalLink size={13} /> Open in new tab</a>}
      </div>
      {error && <p className="tm-error"><AlertTriangle size={14} /> {error}</p>}
      {run?.error && <p className="tm-error"><AlertTriangle size={14} /> {run.error}</p>}

      {status === 'running' && run?.login && (
        <div className="rn-login">
          <span>Sign in to the running app with</span>
          <button onClick={() => copy(run.login.email, 'e')}><code>{run.login.email}</code>{copied === 'e' ? <Check size={12} /> : <Copy size={12} />}</button>
          <button onClick={() => copy(run.login.password, 'p')}><code>{run.login.password}</code>{copied === 'p' ? <Check size={12} /> : <Copy size={12} />}</button>
        </div>
      )}

      {verify && (
        <div className={`rn-verify ${verify.ok ? 'ok' : 'bad'}`}>
          <b>{verify.ok ? <Check size={15} /> : <AlertTriangle size={15} />} {verify.passed} of {verify.total} checks passed</b>
          <ul>{verify.checks.map((c, i) => <li key={i} className={c.ok ? 'ok' : 'bad'}>{c.ok ? <Check size={12} /> : <X size={12} />}<span>{c.name}</span><small>{c.detail}</small></li>)}</ul>
        </div>
      )}

      {isScript && run?.output && <pre className="rn-logs">{run.output}</pre>}
      {status === 'running' && run?.url && (
        <>
          <div className="rn-sizes">{SIZES.map(([k, l, I]) => <button key={k} className={size === k ? 'on' : ''} onClick={() => setSize(k)}><I size={14} /> {l}</button>)}</div>
          <div className="rn-stage"><iframe title="Running app" src={run.url} style={{ width: SIZES.find((s) => s[0] === size)[3] }} /></div>
        </>
      )}
      {(working || status === 'failed' || (status === 'finished' && !isScript)) && logs && <pre className="rn-logs">{logs}</pre>}
      {status === 'stopped' && !run?.error && <div className="tm-empty">Press <b>Run project</b>. The first run can take a minute while packages install; later runs start in seconds.</div>}
    </div>
  )
}

// Live website: there is no server to start apps on, so the generated app runs right here in the browser
// (same UI and logic, demo data kept in this browser). The real server runs on a laptop from the ZIP.
function LiveRun({ api, projectId, previewPath }) {
  const [size, setSize] = useState('desktop'); const [copied, setCopied] = useState(''); const [key, setKey] = useState(0)
  const src = tokenUrl(`${api}${previewPath}`)
  const cmds = [
    `cd $HOME\\Downloads`,
    `Expand-Archive .\\${projectId}.zip -DestinationPath .\\${projectId}_app -Force`,
    `cd .\\${projectId}_app\\${projectId}`,
    'python -m venv .venv',
    '.venv\\Scripts\\activate',
    'pip install -r requirements.txt',
    'uvicorn main:app --port 9100',
  ].join('\n')
  const copy = (text, k) => { try { navigator.clipboard.writeText(text); setCopied(k); setTimeout(() => setCopied(''), 1400) } catch { /* clipboard blocked */ } }
  return (
    <div className="rn">
      <div className="rn-bar">
        <span className="rn-pill rn-pill--running">Running in your browser</span>
        <span className="tm-muted">Demo data · changes stay in this browser</span>
        <span className="tm-spacer" />
        <button className="tm-btn" onClick={() => setKey((k) => k + 1)}><Play size={13} /> Restart</button>
        <a className="tm-btn tm-btn--solid" href={src} target="_blank" rel="noreferrer"><ExternalLink size={13} /> Open full screen</a>
      </div>
      <div className="rn-sizes">{SIZES.map(([k, l, I]) => <button key={k} className={size === k ? 'on' : ''} onClick={() => setSize(k)}><I size={14} /> {l}</button>)}</div>
      <div className="rn-stage"><iframe key={key} title="Running app" src={src} style={{ width: SIZES.find((x) => x[0] === size)[3] }} /></div>
      <details className="rn-laptop">
        <summary>Run the real server (API + database) on your laptop</summary>
        <p className="tm-muted">Download the ZIP first, then paste these in PowerShell. Open http://localhost:9100 and sign in with admin@example.com / admin123.</p>
        <pre className="rn-logs">{cmds}</pre>
        <button className="tm-btn" onClick={() => copy(cmds, 'c')}>{copied === 'c' ? <Check size={13} /> : <Copy size={13} />} Copy commands</button>
      </details>
    </div>
  )
}

export function RunModal({ api, projectId, name, onClose }) {
  return (
    <div className="tm-overlay tm-overlay--run" role="dialog" aria-label="Run project">
      <div className="tm-top"><div className="tm-title"><Play size={17} /><b>Run · {name || projectId}</b></div><button className="tm-icon" onClick={onClose} aria-label="Close"><X size={18} /></button></div>
      <div className="tm-body"><RunView api={api} projectId={projectId} /></div>
    </div>
  )
}
