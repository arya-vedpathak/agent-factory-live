import React, { useId, useState } from 'react'
import { colorFor, compact, num, money } from './format'

const fmt = (format, v) => (format === 'money' ? money(v).replace(/\.00$/, '') : num(v))
const short = (format, v) => (format === 'money' ? compact(v) : compact(v))

export function Chart({ chart, height }) {
  const { type, data, format } = chart
  if (!data.length) return <div className="chart-empty">No data yet</div>
  if (type === 'donut') return <Donut data={data} format={format} />
  if (type === 'line' || chart.bucket) return <Area data={data} format={format} height={height} />
  return <Bars data={data} format={format} />
}

function Bars({ data, format }) {
  const max = Math.max(...data.map((d) => d.value), 1)
  return <div className="bars">{data.slice(0, 8).map((d, i) => (
    <div className="bar-row" key={String(d.key)} title={`${d.label}: ${fmt(format, d.value)}`}>
      <span className="bar-label">{d.label}</span>
      <span className="bar-track"><span className="bar-fill" style={{ width: `${Math.max(3, (d.value / max) * 100)}%`, background: `linear-gradient(90deg, ${colorFor(i)}, color-mix(in srgb, ${colorFor(i)} 65%, transparent))` }} /></span>
      <span className="bar-val">{short(format, d.value)}</span>
    </div>))}</div>
}

function Donut({ data, format }) {
  const items = data.slice(0, 7); const total = items.reduce((s, d) => s + d.value, 0) || 1
  const R = 40, C = 2 * Math.PI * R; let off = 0
  const [hover, setHover] = useState(null)
  const cur = hover != null ? items[hover] : null
  return <div className="donut">
    <svg viewBox="0 0 100 100" width="150" height="150" role="img" aria-label="Distribution">
      <circle cx="50" cy="50" r={R} fill="none" stroke="var(--line)" strokeWidth="11" />
      {items.map((d, i) => { const len = (d.value / total) * C; const el = <circle key={String(d.key)} cx="50" cy="50" r={R} fill="none" stroke={colorFor(i)} strokeWidth={hover === i ? 14 : 11} strokeDasharray={`${Math.max(0, len - 1.2)} ${C - len + 1.2}`} strokeDashoffset={-off} transform="rotate(-90 50 50)" onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} style={{ transition: 'stroke-width .15s' }}><title>{`${d.label}: ${fmt(format, d.value)}`}</title></circle>; off += len; return el })}
      <text x="50" y="49" textAnchor="middle" fontSize="13" fontWeight="700" fill="var(--text)">{short(format, cur ? cur.value : total)}</text>
      <text x="50" y="61" textAnchor="middle" fontSize="6.5" fill="var(--muted)">{cur ? String(cur.label).slice(0, 16) : 'Total'}</text>
    </svg>
    <ul className="legend">{items.map((d, i) => <li key={String(d.key)} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} className={hover === i ? 'on' : ''}><i style={{ background: colorFor(i) }} /><span>{d.label}</span><b>{Math.round((d.value / total) * 100)}%</b></li>)}</ul>
  </div>
}

function Area({ data, format, height = 190 }) {
  const id = useId().replace(/:/g, '')
  const W = 560, H = height, PL = 40, PR = 12, PT = 12, PB = 26
  const max = Math.max(...data.map((d) => d.value), 1) * 1.1
  const [hover, setHover] = useState(null)
  const x = (i) => PL + (data.length === 1 ? (W - PL - PR) / 2 : (i / (data.length - 1)) * (W - PL - PR))
  const y = (v) => PT + (1 - v / max) * (H - PT - PB)
  const pts = data.map((d, i) => [x(i), y(d.value)])
  const path = pts.map((p, i) => {
    if (!i) return `M${p[0]},${p[1]}`
    const [px, py] = pts[i - 1]; const cx = (px + p[0]) / 2
    return `C${cx},${py} ${cx},${p[1]} ${p[0]},${p[1]}`
  }).join(' ')
  const ticks = [0, 0.5, 1].map((t) => max * t)
  const every = Math.max(1, Math.ceil(data.length / 7))
  return <svg viewBox={`0 0 ${W} ${H}`} className="area" role="img" aria-label="Trend" onMouseLeave={() => setHover(null)}>
    <defs><linearGradient id={`g${id}`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="var(--brand)" stopOpacity=".35" /><stop offset="1" stopColor="var(--brand)" stopOpacity="0" /></linearGradient></defs>
    {ticks.map((t, i) => <g key={i}><line x1={PL} x2={W - PR} y1={y(t)} y2={y(t)} stroke="var(--line)" strokeDasharray={i ? '3 4' : ''} /><text x={PL - 6} y={y(t) + 3} fontSize="10" textAnchor="end" fill="var(--muted)">{short(format, t)}</text></g>)}
    <path d={`${path} L${pts[pts.length - 1][0]},${H - PB} L${pts[0][0]},${H - PB} Z`} fill={`url(#g${id})`} />
    <path d={path} fill="none" stroke="var(--brand)" strokeWidth="2.4" strokeLinecap="round" />
    {data.map((d, i) => i % every === 0 && <text key={i} x={x(i)} y={H - 7} fontSize="10" textAnchor="middle" fill="var(--muted)">{String(d.label).slice(0, 10)}</text>)}
    {pts.map((p, i) => <rect key={i} x={p[0] - (W / data.length) / 2} y={0} width={W / data.length} height={H} fill="transparent" onMouseEnter={() => setHover(i)} />)}
    {hover != null && <g pointerEvents="none"><line x1={pts[hover][0]} x2={pts[hover][0]} y1={PT} y2={H - PB} stroke="var(--brand)" strokeOpacity=".35" />
      <circle cx={pts[hover][0]} cy={pts[hover][1]} r="5" fill="var(--card)" stroke="var(--brand)" strokeWidth="2.5" />
      <g transform={`translate(${Math.min(W - 130, Math.max(PL, pts[hover][0] - 60))},${Math.max(2, pts[hover][1] - 44)})`}><rect width="120" height="34" rx="8" fill="var(--text)" opacity=".92" /><text x="10" y="14" fontSize="10" fill="var(--bg)" opacity=".75">{data[hover].label}</text><text x="10" y="27" fontSize="12" fontWeight="700" fill="var(--bg)">{fmt(format, data[hover].value)}</text></g></g>}
  </svg>
}

export function Sparkline({ values, color = 'var(--brand)' }) {
  if (!values || values.length < 2) return null
  const W = 90, H = 30, max = Math.max(...values, 1), min = Math.min(...values, 0)
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * W},${H - 3 - ((v - min) / (max - min || 1)) * (H - 6)}`).join(' ')
  return <svg className="spark" viewBox={`0 0 ${W} ${H}`} width={W} height={H} aria-hidden="true"><polyline points={pts} fill="none" stroke={color} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
}
