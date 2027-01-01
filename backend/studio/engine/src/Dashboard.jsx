import React, { useCallback, useEffect, useState } from 'react'
import { Icon, iconFor } from './icons'
import { Chart, Sparkline } from './charts'
import { fmtField, fmtKpi } from './format'
import { Avatar, Badge, Empty, Skeleton } from './ui'
import { useLive } from './EntityPage'

const greet = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening' }
const titleOf = (e, r) => String(r?.[e.title_field] ?? `${e.singular} #${r?.id}`)
const kpiIcon = (k, ents) => (k.format === 'money' ? 'wallet' : k.format === 'percent' ? 'percent' : ents[k.entity]?.iconName || 'layers')

export default function Dashboard({ adapter, bp, go, user, feed }) {
  const [d, setD] = useState(null); const [recent, setRecent] = useState({}); const [err, setErr] = useState('')
  const ents = Object.fromEntries(bp.entities.map((e) => [e.key, e]))
  const load = useCallback(async () => {
    try {
      setD(await adapter.dashboard()); const r = {}
      for (const x of bp.dashboard.recent) r[x.entity + x.title] = (await adapter.list(x.entity, { page_size: Math.min(x.limit || 5, 6), sort: '-id' })).items
      setRecent(r); setErr('')
    } catch (x) { setErr(x.message) }
  }, [adapter, bp])
  useEffect(() => { load() }, [load]); useLive(adapter, null, load)
  const trend = d?.charts.find((c) => c.bucket && c.data.length > 1)
  const quick = bp.entities.filter((e) => !e.fields.some((f) => f.type === 'ref' && f.required)).slice(0, 3)
  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' })

  return <div className="page dash">
    <section className="hero">
      <div className="hero-text"><span className="eyebrow"><span className="live-dot" /> {today}</span><h1>{greet()}{user?.name ? `, ${user.name.split(' ')[0]}` : ''}</h1><p className="muted">{bp.tagline || `Here is what is happening in ${bp.name} today.`}</p></div>
      <div className="hero-actions">{quick.map((e, i) => <button key={e.key} className={`btn ${i === 0 ? 'primary' : ''}`} onClick={() => go(`#/e/${e.key}?new=1`)}><Icon name="plus" size={16} /> New {e.singular.toLowerCase()}</button>)}</div>
    </section>
    {err && <div className="banner err"><Icon name="alert" size={16} />{err}</div>}
    {!d ? <Skeleton rows={6} /> : <>
      <div className="kpis">{d.kpis.map((k, i) => <button className="card kpi" key={i} style={{ '--k': `var(--c${i % 8})` }} onClick={() => ents[bp.dashboard.kpis[i]?.entity] && go(`#/e/${bp.dashboard.kpis[i].entity}`)}>
        <div className="kpi-top"><span className="kpi-icon"><Icon name={kpiIcon(bp.dashboard.kpis[i] || {}, ents)} size={18} /></span><span className="kpi-label">{k.label}</span></div>
        <div className="kpi-bottom"><b>{fmtKpi(k.format, k.value)}</b>{trend && bp.dashboard.charts[d.charts.indexOf(trend)]?.entity === bp.dashboard.kpis[i]?.entity && i === d.kpis.findIndex((_, j) => bp.dashboard.kpis[j]?.entity === bp.dashboard.charts[d.charts.indexOf(trend)]?.entity) ? <Sparkline values={trend.data.map((x) => x.value)} color={`var(--c${i % 8})`} /> : <Icon name="arrowRight" size={16} className="kpi-go" />}</div></button>)}</div>

      <div className="dash-grid">
        {d.charts.map((c, i) => <div className={`card chart-card ${c.bucket || c.type === 'line' ? 'span2' : ''}`} key={i}>
          <div className="card-head"><div><h3>{c.title}</h3><span className="muted small">{c.data.length} {c.bucket ? 'periods' : 'groups'} · {c.format === 'money' ? 'value' : 'count'}</span></div><span className="chip"><Icon name={c.type === 'donut' ? 'pie' : c.bucket ? 'chart' : 'bars'} size={13} /></span></div>
          <Chart chart={c} /></div>)}
      </div>

      <div className="dash-grid">
        {bp.dashboard.recent.map((x) => { const e = ents[x.entity]; const rows = recent[x.entity + x.title] || []; const st = e.fields.find((f) => f.type === 'enum'); const m = e.fields.find((f) => f.type === 'money')
          return <div className="card list-card" key={x.entity + x.title}><div className="card-head"><div><h3>{x.title}</h3><span className="muted small">{e.label}</span></div><a className="link-btn" href={`#/e/${e.key}`}>View all <Icon name="arrowRight" size={14} /></a></div>
            {rows.length ? <table className="mini-table"><tbody>{rows.map((r) => <tr key={r.id} onClick={() => go(`#/e/${e.key}?open=${r.id}`)}><td><span className="title-cell"><Avatar text={titleOf(e, r)} size={28} /><span><b>{titleOf(e, r)}</b><small className="muted">{r.created_at ? new Date(r.created_at).toLocaleDateString() : `#${r.id}`}</small></span></span></td>{m && <td className="num">{fmtField(m, r[m.name])}</td>}<td className="right">{st ? <Badge f={st} v={r[st.name]} /> : null}</td></tr>)}</tbody></table>
              : <Empty icon={e.iconName} title="Nothing yet" body={`New ${e.label.toLowerCase()} will appear here.`} />}</div> })}
        <div className="card list-card"><div className="card-head"><div><h3>Live activity</h3><span className="muted small">Updates from your team, in real time</span></div><span className="live-pill"><span className="live-dot" /> Live</span></div>
          {feed.length ? <ul className="feed">{feed.slice(0, 7).map((f, i) => <li key={i}><span className="feed-icon"><Icon name={ents[f.entity]?.iconName || 'activity'} size={15} /></span><div><b>{ents[f.entity]?.label || f.entity}</b> updated<small className="muted">{f.at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small></div></li>)}</ul>
            : <Empty icon="activity" title="All quiet" body="Changes made by anyone on your team show up here instantly." />}</div>
      </div>
    </>}
  </div>
}
export { iconFor }
