// KPI cards and charts. Aggregated in SQL; month buckets are grouped in JS so SQLite and PostgreSQL behave alike.
const { db } = require('./db')
const { BP, ENT } = require('./registry')
const { titleOf } = require('./crud')

const num = (v) => Math.round((Number(v) || 0) * 100) / 100
function applyFilter(qb, flt) {
  for (const [k, v] of Object.entries(flt || {})) {
    const val = typeof v === 'boolean' ? (v ? 1 : 0) : v
    Array.isArray(val) ? qb.whereIn(k, val) : qb.where(k, val)
  }
  return qb
}
async function build() {
  const kpis = []
  for (const k of BP.dashboard.kpis) {
    const qb = applyFilter(db(k.entity), k.filter)
    const res = k.agg === 'count' ? await qb.count({ v: '*' }).first() : await qb[k.agg]({ v: k.field }).first()
    kpis.push({ label: k.label, format: k.format, value: num(res.v) })
  }
  const charts = []
  for (const c of BP.dashboard.charts) {
    const e = ENT[c.entity]; const gf = e.fmap[c.group_by]
    const format = c.agg === 'count' ? 'number' : (e.fmap[c.field].type === 'money' ? 'money' : 'number')
    let data = []
    if (c.bucket) {
      const cols = c.agg === 'count' ? [c.group_by] : [c.group_by, c.field]
      const rows = await applyFilter(db(c.entity).whereNotNull(c.group_by), c.filter).select(cols)
      const groups = new Map()
      for (const r of rows) { const key = String(r[c.group_by]).slice(0, 7); if (!groups.has(key)) groups.set(key, []); groups.get(key).push(c.agg === 'count' ? 1 : Number(r[c.field]) || 0) }
      const agg = { count: (a) => a.length, sum: (a) => a.reduce((x, y) => x + y, 0), avg: (a) => a.reduce((x, y) => x + y, 0) / a.length, min: (a) => Math.min(...a), max: (a) => Math.max(...a) }[c.agg]
      data = [...groups.entries()].sort((a, b) => (a[0] > b[0] ? 1 : -1)).map(([key, vals]) => ({ key, label: key, value: num(agg(vals)) }))
    } else {
      const qb = applyFilter(db(c.entity).whereNotNull(c.group_by), c.filter).groupBy(c.group_by).select({ k: c.group_by })
      const rows = c.agg === 'count' ? await qb.count({ v: '*' }) : await qb[c.agg]({ v: c.field })
      for (const r of rows) {
        let label = String(r.k)
        if (gf.type === 'ref') { const t = await db(gf.ref).where({ id: r.k }).first(); label = t ? titleOf(ENT[gf.ref], t) : `#${r.k}` }
        else if (gf.type === 'bool') label = r.k ? 'Yes' : 'No'
        data.push({ key: r.k, label, value: num(r.v) })
      }
      data.sort((a, b) => b.value - a.value)
    }
    charts.push({ title: c.title, type: c.type, bucket: c.bucket || null, format, data: data.slice(0, 14) })
  }
  return { kpis, charts }
}
module.exports = { build }
