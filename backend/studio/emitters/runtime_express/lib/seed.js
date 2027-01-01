// Load demo data from seed_data.json on first start (only when every table is empty).
const fs = require('fs')
const path = require('path')
const { db, isPg } = require('./db')
const { ENT } = require('./registry')
const { order } = require('./schema')
const { recomputeAll } = require('./crud')

async function seedIfEmpty() {
  const file = path.join(__dirname, '..', 'seed_data.json')
  if (!fs.existsSync(file)) return false
  for (const k of Object.keys(ENT)) if (Number((await db(k).count({ n: '*' }).first()).n) > 0) return false
  const data = JSON.parse(fs.readFileSync(file, 'utf8'))
  for (const key of order()) {
    const e = ENT[key]
    const rows = (data[key] || []).map((r) => {
      const o = { id: r.id }
      for (const f of e.fields) if (!f.computed && f.name in r) o[f.name] = f.type === 'bool' ? (r[f.name] === null ? null : r[f.name] ? 1 : 0) : r[f.name]
      return o
    })
    for (let i = 0; i < rows.length; i += 50) await db.batchInsert(key, rows.slice(i, i + 50), 50)
  }
  await recomputeAll()
  if (isPg) for (const key of Object.keys(ENT)) await db.raw(`SELECT setval(pg_get_serial_sequence('${key}', 'id'), COALESCE((SELECT MAX(id) FROM "${key}"), 1))`)
  return true
}
module.exports = { seedIfEmpty }
