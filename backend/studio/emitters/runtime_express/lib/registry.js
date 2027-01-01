const fs = require('fs')
const path = require('path')
const BP = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'blueprint.json'), 'utf8'))
const ENT = Object.fromEntries(BP.entities.map((e) => [e.key, { ...e, fmap: Object.fromEntries(e.fields.map((f) => [f.name, f])) }]))
// child entity -> [{ parent, field }] for roll-ups
const ROLLUP_PARENTS = {}
for (const p of BP.entities) for (const f of p.fields) if (f.rollup) (ROLLUP_PARENTS[f.rollup.entity] ||= []).push({ parent: p.key, field: f.name })
module.exports = { BP, ENT, ROLLUP_PARENTS }
