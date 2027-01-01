// Generic, blueprint-driven CRUD: search / filter / sort / pagination, stored computed values, ref labels.
const { db } = require('./db')
const { ENT, ROLLUP_PARENTS } = require('./registry')
const { evaluate, roundFor } = require('./computed')
const events = require('./events')

class HttpError extends Error { constructor(status, detail, errors) { super(detail); this.status = status; this.detail = detail; this.errors = errors } }
const NUM = new Set(['int', 'float', 'percent', 'money'])
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

const iso = (v) => {
  if (v instanceof Date) return v.toISOString().slice(0, 10)
  return v
}
function normalizeOut(entity, row) {
  const out = { id: row.id, created_at: row.created_at, updated_at: row.updated_at }
  for (const f of entity.fields) {
    let v = row[f.name]
    if (v === undefined) v = null
    if (f.type === 'bool' && v !== null) v = Boolean(v)
    if (f.type === 'date' && v) v = String(iso(v)).slice(0, 10)
    if (f.type === 'datetime' && v) v = String(iso(v)).replace(' ', 'T').slice(0, 16)
    out[f.name] = v
  }
  return out
}
const titleOf = (entity, row) => (row[entity.title_field] != null && row[entity.title_field] !== '' ? String(row[entity.title_field]) : `${entity.singular} #${row.id}`)

async function withLabels(entity, rows) {
  const items = rows.map((r) => ({ ...normalizeOut(entity, r), _labels: {} }))
  for (const f of entity.fields.filter((x) => x.type === 'ref')) {
    const ids = [...new Set(items.map((i) => i[f.name]).filter((v) => v != null))]
    if (!ids.length) continue
    const target = ENT[f.ref]
    const trows = await db(f.ref).whereIn('id', ids)
    const map = new Map(trows.map((t) => [t.id, titleOf(target, t)]))
    for (const it of items) if (it[f.name] != null) it._labels[f.name] = map.get(it[f.name]) || `#${it[f.name]}`
  }
  return items
}

function prepare(entity, body, partial) {
  const data = {}; const errors = {}
  for (const f of entity.fields) {
    if (f.computed) continue
    if (partial && !(f.name in body)) continue
    let v = body[f.name]
    if (v === '' || v === undefined) v = null
    if (v === null && !partial && f.default !== null && f.default !== undefined) {
      v = f.default === 'today' ? (f.type === 'datetime' ? new Date().toISOString().slice(0, 16) : new Date().toISOString().slice(0, 10)) : f.default
    }
    if (v === null) { if (f.required && f.type !== 'bool') errors[f.name] = 'This field is required'; data[f.name] = f.type === 'bool' ? false : null; continue }
    if (NUM.has(f.type) || f.type === 'ref') { v = Number(v); if (!Number.isFinite(v)) { errors[f.name] = `${f.label} must be a number`; continue } if (f.type === 'int' || f.type === 'ref') v = Math.trunc(v); if (f.type === 'money') v = Math.round(v * 100) / 100 }
    else if (f.type === 'bool') v = v === true || v === 'true' || v === 1
    else {
      v = String(v)
      if (f.type === 'enum' && !f.options.includes(v)) { errors[f.name] = `${f.label} must be one of: ${f.options.join(', ')}`; continue }
      if (f.type === 'email' && !EMAIL.test(v)) { errors[f.name] = 'Enter a valid email address'; continue }
      if (f.type !== 'text' && v.length > 500) { errors[f.name] = 'Too long'; continue }
    }
    data[f.name] = v
  }
  return { data, errors }
}

async function checkRefsAndUnique(entity, data, selfId, errors) {
  for (const f of entity.fields) {
    const v = data[f.name]
    if (v === undefined || v === null || f.computed) continue
    if (f.type === 'ref' && !(await db(f.ref).where({ id: v }).first())) errors[f.name] = `${f.label} does not exist`
    else if (f.unique) {
      const q = db(entity.key).where(f.name, v)
      if (selfId != null) q.whereNot('id', selfId)
      if (await q.first()) errors[f.name] = `${f.label} must be unique`
    }
  }
}

async function recompute(trx, key, id, propagate = true, extraParents = []) {
  const entity = ENT[key]
  const row = await trx(key).where({ id }).first()
  if (!row) return
  const patch = {}
  for (const name of entity.computed_order) {
    const f = entity.fmap[name]
    if (f.rollup) {
      const r = f.rollup
      let q = trx(r.entity).where(r.fk, id)
      let val
      if (r.agg === 'count') val = Number((await q.count({ n: '*' }).first()).n) || 0
      else { const res = await q[r.agg]({ v: r.field }).first(); val = Number(res.v) || 0 }
      patch[name] = roundFor(f.type, val)
    } else if (f.formula) {
      patch[name] = roundFor(f.type, evaluate(f.formula, { ...row, ...patch }))
    }
    row[name] = patch[name]
  }
  if (Object.keys(patch).length) await trx(key).where({ id }).update(patch)
  if (propagate) await propagateUp(trx, key, row, extraParents)
}
async function propagateUp(trx, key, row, extraParents = []) {
  for (const { parent, field } of ROLLUP_PARENTS[key] || []) {
    const fk = ENT[parent].fmap[field].rollup.fk
    const ids = new Set([row ? row[fk] : null])
    for (const [pk, pid] of extraParents) if (pk === `${parent}.${fk}`) ids.add(pid)
    for (const pid of ids) if (pid != null) await recompute(trx, parent, pid, true)
  }
}
async function recomputeAll() {
  for (let pass = 0; pass < 3; pass++) for (const key of Object.keys(ENT)) for (const r of await db(key).select('id')) await recompute(db, key, r.id, false)
}

const announce = (key) => { events.publish(key); for (const p of ROLLUP_PARENTS[key] || []) events.publish(p.parent) }

async function list(key, q) {
  const entity = ENT[key]
  let qb = db(key)
  const text = String(q.q || '').trim()
  const cols = entity.fields.filter((f) => f.searchable).map((f) => f.name)
  if (text && cols.length) qb = qb.where((b) => cols.forEach((c) => b.orWhereRaw(`LOWER(CAST(?? AS TEXT)) LIKE ?`, [c, `%${text.toLowerCase()}%`])))
  const reserved = new Set(['q', 'sort', 'page', 'page_size', 'token'])
  for (const [name, raw] of Object.entries(q)) {
    const f = entity.fmap[name]
    if (reserved.has(name) || !f || raw === '' || raw == null) continue
    let v = raw
    if (f.type === 'bool') v = ['1', 'true', 'yes'].includes(String(raw).toLowerCase()) ? 1 : 0
    else if (f.type === 'ref' || f.type === 'int') v = parseInt(raw, 10)
    else if (NUM.has(f.type)) v = parseFloat(raw)
    if (typeof v === 'number' && Number.isNaN(v)) continue
    qb = qb.where(name, v)
  }
  const sort = String(q.sort || entity.sort || '-id')
  const col = sort.replace(/^-/, '')
  const sortCol = entity.fmap[col] || ['id', 'created_at', 'updated_at'].includes(col) ? col : 'id'
  const page = Math.max(1, parseInt(q.page, 10) || 1)
  const size = Math.max(1, Math.min(parseInt(q.page_size, 10) || 25, 1000))
  const total = Number((await qb.clone().count({ n: '*' }).first()).n)
  const rows = await qb.orderBy(sortCol, sort.startsWith('-') ? 'desc' : 'asc').orderBy('id', 'desc').limit(size).offset((page - 1) * size)
  return { items: await withLabels(entity, rows), total, page, page_size: size }
}
async function options(key) {
  const entity = ENT[key]
  const rows = await db(key).orderBy(entity.title_field).limit(500)
  return rows.map((r) => ({ id: r.id, label: titleOf(entity, r) }))
}
async function get(key, id) {
  const row = await db(key).where({ id }).first()
  if (!row) throw new HttpError(404, `${ENT[key].singular} not found`)
  return (await withLabels(ENT[key], [row]))[0]
}
async function create(key, body) {
  const entity = ENT[key]
  const { data, errors } = prepare(entity, body || {}, false)
  await checkRefsAndUnique(entity, data, null, errors)
  if (Object.keys(errors).length) throw new HttpError(422, 'Please fix the highlighted fields', errors)
  let id
  await db.transaction(async (trx) => {
    const res = await trx(key).insert(data).returning('id')
    id = typeof res[0] === 'object' ? res[0].id : res[0]
    await recompute(trx, key, id)
  })
  announce(key)
  return get(key, id)
}
async function update(key, id, body) {
  const entity = ENT[key]
  const existing = await db(key).where({ id }).first()
  if (!existing) throw new HttpError(404, `${entity.singular} not found`)
  const { data, errors } = prepare(entity, body || {}, true)
  await checkRefsAndUnique(entity, data, id, errors)
  if (Object.keys(errors).length) throw new HttpError(422, 'Please fix the highlighted fields', errors)
  const old = []
  for (const { parent, field } of ROLLUP_PARENTS[key] || []) { const fk = ENT[parent].fmap[field].rollup.fk; if (fk in data) old.push([`${parent}.${fk}`, existing[fk]]) }
  await db.transaction(async (trx) => {
    await trx(key).where({ id }).update({ ...data, updated_at: new Date().toISOString() })
    await recompute(trx, key, id, true, old)
  })
  announce(key)
  return get(key, id)
}
async function remove(key, id) {
  const entity = ENT[key]
  const row = await db(key).where({ id }).first()
  if (!row) throw new HttpError(404, `${entity.singular} not found`)
  try {
    await db.transaction(async (trx) => {
      await trx(key).where({ id }).delete()
      for (const { parent, field } of ROLLUP_PARENTS[key] || []) {
        const fk = ENT[parent].fmap[field].rollup.fk
        if (row[fk] != null) await recompute(trx, parent, row[fk], true)
      }
      // cascade deletes may have removed rows counted by other roll-ups
      for (const [ck, ce] of Object.entries(ENT)) {
        if (!ce.fields.some((f) => f.type === 'ref' && f.ref === key && f.cascade)) continue
        for (const { parent } of ROLLUP_PARENTS[ck] || []) if (parent !== key) for (const p of await trx(parent).select('id')) await recompute(trx, parent, p.id, false)
      }
    })
  } catch (e) {
    if (/FOREIGN KEY|foreign key|violates/i.test(String(e.message))) throw new HttpError(409, `Cannot delete this ${entity.singular.toLowerCase()}: other records still depend on it.`)
    throw e
  }
  events.publish(key)
  return { deleted: true }
}
module.exports = { list, options, get, create, update, remove, recomputeAll, HttpError, titleOf }
