// Blueprint-driven API tests: full CRUD, validation and roll-ups for every entity.
process.env.AUTH_REQUIRED = 'false'
process.env.SEED_DEMO_DATA = 'false'
process.env.SQLITE_FILE = require('path').join(require('os').tmpdir(), `t-${Date.now()}.db`)
const test = require('node:test')
const assert = require('node:assert/strict')
const { app, init } = require('../server')
const BP = require('../blueprint.json')
const ents = Object.fromEntries(BP.entities.map((e) => [e.key, e]))
let base, server
const call = async (method, p, body) => {
  const res = await fetch(base + p, { method, headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined })
  return { status: res.status, body: await res.json() }
}
let n = 0
const SAMPLE = { string: (f) => `${f.label} ${++n}`, text: () => 'Some notes', int: () => 3, float: () => 2.5, percent: () => 10, money: () => 100, bool: () => true, date: () => '2026-01-15', datetime: () => '2026-01-15T10:30', email: () => `t${++n}@example.com`, phone: () => '+91 9000000000', url: () => 'https://example.com' }
async function payload(key, depth = 0) {
  const p = {}
  for (const f of ents[key].fields) {
    if (f.computed) continue
    if (f.type === 'ref') { if (f.required && depth < 6) { const r = await call('POST', `/api/${f.ref}`, await payload(f.ref, depth + 1)); assert.equal(r.status, 201, JSON.stringify(r.body)); p[f.name] = r.body.id } }
    else if (f.type === 'enum') p[f.name] = f.options[0]
    else if (f.required || SAMPLE[f.type]) p[f.name] = SAMPLE[f.type](f)
  }
  return p
}
test.before(async () => { await init(); server = app.listen(0); base = `http://127.0.0.1:${server.address().port}` })
test.after(async () => { server.closeAllConnections?.(); server.close(); await require('../lib/db').db.destroy() })

test('health, meta, dashboard', async () => {
  assert.equal((await call('GET', '/api/health')).body.status, 'ok')
  assert.ok((await call('GET', '/api/meta')).body.entities.length)
  assert.ok((await call('GET', '/api/dashboard')).body.kpis)
})
test('CRUD for every entity', async () => {
  for (const key of Object.keys(ents)) {
    const c = await call('POST', `/api/${key}`, await payload(key))
    assert.equal(c.status, 201, `${key}: ${JSON.stringify(c.body)}`)
    assert.equal((await call('GET', `/api/${key}/${c.body.id}`)).status, 200)
    assert.ok((await call('GET', `/api/${key}?page_size=5`)).body.total >= 1)
    const editable = ents[key].fields.find((f) => f.type === 'string' && !f.computed && !f.unique)
    if (editable) { const u = await call('PUT', `/api/${key}/${c.body.id}`, { [editable.name]: 'Edited value' }); assert.equal(u.body[editable.name], 'Edited value') }
  }
})
test('required fields are validated', async () => {
  for (const key of Object.keys(ents)) {
    if (ents[key].fields.some((f) => f.required && !f.computed && f.default == null)) {
      const r = await call('POST', `/api/${key}`, {})
      assert.equal(r.status, 422, key); assert.ok(r.body.errors)
    }
  }
})
test('roll-ups recompute', async () => {
  for (const [key, e] of Object.entries(ents)) for (const f of e.fields) {
    if (!f.rollup || !['count', 'sum'].includes(f.rollup.agg)) continue
    if (f.rollup.agg === 'sum' && ents[f.rollup.entity].fields.find((c) => c.name === f.rollup.field).computed) continue
    const parent = (await call('POST', `/api/${key}`, await payload(key))).body
    const before = (await call('GET', `/api/${key}/${parent.id}`)).body[f.name]
    const cp = await payload(f.rollup.entity); cp[f.rollup.fk] = parent.id
    assert.equal((await call('POST', `/api/${f.rollup.entity}`, cp)).status, 201)
    const after = (await call('GET', `/api/${key}/${parent.id}`)).body[f.name]
    assert.notEqual(after, before, `${key}.${f.name}`)
    return
  }
})
