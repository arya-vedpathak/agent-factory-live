import { useEffect, useState } from 'react'
import { FileCode2, LoaderCircle, Save, Wand2 } from 'lucide-react'
import { Modal, useToast } from './ui'
import { req } from './api'

// Edit a generated project's files by hand, or ask the AI for reviewed changes (original files are backed up on apply).
export default function Editor({ project, onClose, onChanged }) {
  const toast = useToast()
  const [files, setFiles] = useState([]); const [sel, setSel] = useState(''); const [text, setText] = useState(''); const [busy, setBusy] = useState(true); const [err, setErr] = useState('')
  const [mode, setMode] = useState('manual'); const [instr, setInstr] = useState(''); const [proposal, setProposal] = useState(null); const [q, setQ] = useState('')
  const hid = project.history_id
  const load = async (keep) => {
    setBusy(true)
    try { const d = await req(`/api/projects/${encodeURIComponent(hid)}/files`); setFiles(d.files || []); const f = (d.files || []).find((x) => x.path === (keep || sel)) || (d.files || []).find((x) => x.path === 'README.md') || d.files?.[0]; if (f) { setSel(f.path); setText(f.content) } setErr('') }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  useEffect(() => { load() }, [hid])
  const cur = files.find((f) => f.path === sel)
  const dirty = cur && cur.content !== text
  const save = async () => {
    setBusy(true)
    try { await req(`/api/projects/${encodeURIComponent(hid)}/file`, { method: 'PUT', body: { path: sel, content: text } }); setFiles((fs) => fs.map((f) => (f.path === sel ? { ...f, content: text } : f))); toast(`Saved ${sel}`); onChanged?.() }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const ask = async () => {
    setBusy(true); setProposal(null)
    try { const d = await req(`/api/projects/${encodeURIComponent(hid)}/ai-edit`, { method: 'POST', body: { instruction: instr } }); setProposal(d); if (!d.changes?.length) toast(d.summary || 'The AI did not propose changes.', 'info') }
    catch (e) { toast(e.message, 'err') } finally { setBusy(false) }
  }
  const apply = async () => {
    setBusy(true)
    try { await req(`/api/projects/${encodeURIComponent(hid)}/apply-ai-edits`, { method: 'POST', body: { changes: proposal.changes } }); toast(`Applied ${proposal.changes.length} change(s). Originals were backed up.`); setProposal(null); setInstr(''); await load(sel); onChanged?.() }
    catch (e) { toast(e.message, 'err'); setBusy(false) }
  }
  const pick = (p) => { if (dirty && !window.confirm('Discard unsaved changes?')) return; const f = files.find((x) => x.path === p); setSel(p); setText(f.content) }
  return <Modal wide title={`Edit · ${project.name || project.project_id}`} onClose={() => { if (!dirty || window.confirm('Discard unsaved changes?')) onClose() }}
    foot={<><div className="fx-seg"><button className={mode === 'manual' ? 'on' : ''} onClick={() => setMode('manual')}>Edit by hand</button><button className={mode === 'ai' ? 'on' : ''} onClick={() => setMode('ai')}><Wand2 size={14} /> Ask AI</button></div><span className="fx-spacer" />
      {mode === 'manual' ? <button className="fx-btn fx-btn--primary" disabled={!dirty || busy} onClick={save}><Save size={15} /> Save file</button>
        : proposal?.changes?.length ? <button className="fx-btn fx-btn--primary" disabled={busy} onClick={apply}>Apply {proposal.changes.length} change(s)</button>
          : <button className="fx-btn fx-btn--primary" disabled={busy || instr.trim().length < 5} onClick={ask}>{busy ? <LoaderCircle size={15} className="fx-spin" /> : <Wand2 size={15} />} Propose changes</button>}</>}>
    {err ? <div className="fx-banner fx-banner--err">{err}</div> : <div className="fx-editor">
      <aside><input className="fx-input sm" placeholder="Filter files…" value={q} onChange={(e) => setQ(e.target.value)} /><ul>{files.filter((f) => !q || f.path.toLowerCase().includes(q.toLowerCase())).map((f) => <li key={f.path}><button className={f.path === sel ? 'on' : ''} onClick={() => pick(f.path)}><FileCode2 size={13} />{f.path}</button></li>)}</ul></aside>
      <div className="fx-editor-main">{mode === 'manual' ? <><div className="fx-editor-bar"><b>{sel}</b>{dirty && <em>unsaved</em>}{busy && <LoaderCircle size={14} className="fx-spin" />}</div><textarea spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} /></>
        : <div className="fx-ai-edit"><label className="fx-label">What should change?</label><textarea className="fx-textarea" rows={4} value={instr} onChange={(e) => setInstr(e.target.value)} placeholder="e.g. Add a /api/reports endpoint that returns monthly totals, and document it in the README" />
          {proposal && <><p className="fx-p">{proposal.summary}</p>{(proposal.changes || []).map((c, i) => <details key={i} className="fx-change" open={i === 0}><summary><b>{c.path}</b> <span className="fx-muted">{c.reason || c.action || ''}</span></summary><pre>{(c.content || '').slice(0, 6000)}</pre></details>)}</>}</div>}</div></div>}
  </Modal>
}
