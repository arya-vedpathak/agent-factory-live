// Create tables straight from blueprint.json (parents first).
const { db } = require('./db')
const { ENT } = require('./registry')

function order() {
  const done = new Set(); const out = []
  const keys = Object.keys(ENT)
  while (out.length < keys.length) {
    let progressed = false
    for (const k of keys) {
      if (done.has(k)) continue
      const deps = ENT[k].fields.filter((f) => f.type === 'ref' && f.ref !== k).map((f) => f.ref)
      if (deps.every((d) => done.has(d))) { done.add(k); out.push(k); progressed = true }
    }
    if (!progressed) { for (const k of keys) if (!done.has(k)) { done.add(k); out.push(k) } }
  }
  return out
}

async function migrate() {
  for (const key of order()) {
    if (await db.schema.hasTable(key)) continue
    await db.schema.createTable(key, (t) => {
      t.increments('id')
      t.timestamp('created_at').defaultTo(db.fn.now())
      t.timestamp('updated_at').defaultTo(db.fn.now())
      for (const f of ENT[key].fields) {
        let col
        switch (f.type) {
          case 'text': col = t.text(f.name); break
          case 'int': col = t.integer(f.name); break
          case 'float': case 'percent': case 'money': col = t.double(f.name); break
          case 'bool': col = t.boolean(f.name); break
          case 'date': col = t.date(f.name); break
          case 'datetime': col = t.datetime(f.name); break
          case 'enum': col = t.string(f.name, 40); break
          case 'phone': col = t.string(f.name, 40); break
          case 'url': col = t.string(f.name, 500); break
          case 'ref':
            col = t.integer(f.name).references('id').inTable(f.ref).onDelete(f.cascade ? 'CASCADE' : (f.required ? 'RESTRICT' : 'SET NULL')); break
          default: col = t.string(f.name, 255)
        }
        if (f.required) col.notNullable()
        if (f.unique) col.unique()
        else if (['ref', 'enum', 'date', 'datetime', 'bool'].includes(f.type)) col.index()
      }
    })
  }
  if (!(await db.schema.hasTable('app_users'))) {
    await db.schema.createTable('app_users', (t) => {
      t.increments('id'); t.string('email', 255).notNullable().unique(); t.string('name', 120); t.string('role', 30).defaultTo('admin')
      t.string('password_hash', 255).notNullable(); t.timestamp('created_at').defaultTo(db.fn.now())
    })
  }
}
module.exports = { migrate, order }
