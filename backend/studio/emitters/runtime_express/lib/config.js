// Runtime configuration (environment variables with safe local defaults).
const path = require('path')
try { require('dotenv').config({ path: path.join(__dirname, '..', '.env') }) } catch { /* optional */ }
const bool = (v, d) => (v === undefined ? d : ['1', 'true', 'yes'].includes(String(v).toLowerCase()))
module.exports = {
  ROOT: path.join(__dirname, '..'),
  DATABASE_URL: process.env.DATABASE_URL || '',
  SQLITE_FILE: process.env.SQLITE_FILE || path.join(__dirname, '..', 'app.db'),
  SECRET_KEY: process.env.SECRET_KEY || 'dev-only-change-me-please-use-a-long-random-string',
  AUTH_REQUIRED: bool(process.env.AUTH_REQUIRED, true),
  SEED_DEMO_DATA: bool(process.env.SEED_DEMO_DATA, true),
  ADMIN_EMAIL: (process.env.ADMIN_EMAIL || 'admin@example.com').trim().toLowerCase(),
  ADMIN_PASSWORD: process.env.ADMIN_PASSWORD || 'admin123',
  TOKEN_HOURS: Number(process.env.TOKEN_HOURS || 12),
  CORS_ORIGINS: process.env.CORS_ORIGINS || '*',
  PORT: Number(process.env.PORT || 3000),
}
