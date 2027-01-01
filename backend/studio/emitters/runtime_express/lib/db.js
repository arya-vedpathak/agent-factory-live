// knex: SQLite (better-sqlite3) for zero-setup dev, PostgreSQL when DATABASE_URL is set.
const knex = require('knex')
const cfg = require('./config')

const isPg = /^postgres(ql)?:\/\//.test(cfg.DATABASE_URL)
if (isPg) {
  const types = require('pg').types
  for (const oid of [1082, 1114, 1184]) types.setTypeParser(oid, (v) => v) // keep dates as ISO-like strings
  types.setTypeParser(20, (v) => parseInt(v, 10))                        // bigint (COUNT) -> number
  types.setTypeParser(1700, (v) => parseFloat(v))                        // numeric (SUM/AVG) -> number
}
const db = isPg
  ? knex({ client: 'pg', connection: cfg.DATABASE_URL, pool: { min: 0, max: 10 } })
  : knex({
      client: 'better-sqlite3', connection: { filename: cfg.SQLITE_FILE }, useNullAsDefault: true,
      pool: { afterCreate: (conn, done) => { conn.pragma('journal_mode = WAL'); conn.pragma('foreign_keys = ON'); done() } },
    })
module.exports = { db, isPg }
