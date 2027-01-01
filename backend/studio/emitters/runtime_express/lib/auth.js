// Authentication: PBKDF2 password hashes + signed JWT bearer tokens.
const crypto = require('crypto')
const { promisify } = require('util')
const jwt = require('jsonwebtoken')
const cfg = require('./config')
const { db } = require('./db')
const pbkdf2 = promisify(crypto.pbkdf2)

async function hashPassword(password, salt = crypto.randomBytes(16), iterations = 200000) {
  const digest = await pbkdf2(password, salt, iterations, 32, 'sha256')
  return `pbkdf2$${iterations}$${salt.toString('hex')}$${digest.toString('hex')}`
}
async function verifyPassword(password, stored) {
  try {
    const [, iters, salt, digest] = stored.split('$')
    const cand = await pbkdf2(password, Buffer.from(salt, 'hex'), Number(iters), 32, 'sha256')
    return crypto.timingSafeEqual(cand, Buffer.from(digest, 'hex'))
  } catch { return false }
}
async function ensureAdmin() {
  const any = await db('app_users').first()
  if (any) return
  await db('app_users').insert({ email: cfg.ADMIN_EMAIL, name: 'Administrator', role: 'admin', password_hash: await hashPassword(cfg.ADMIN_PASSWORD) })
  if (cfg.ADMIN_PASSWORD === 'admin123') console.warn('⚠  Default admin created (admin@example.com / admin123). Set ADMIN_EMAIL / ADMIN_PASSWORD before going live.')
}
const makeToken = (user) => jwt.sign({ sub: user.email }, cfg.SECRET_KEY, { expiresIn: `${cfg.TOKEN_HOURS}h` })

async function requireUser(req, res, next) {
  if (!cfg.AUTH_REQUIRED) return next()
  const h = req.headers.authorization || ''
  const token = h.toLowerCase().startsWith('bearer ') ? h.slice(7) : req.query.token
  try {
    const { sub } = jwt.verify(token, cfg.SECRET_KEY)
    const user = await db('app_users').where({ email: sub }).first()
    if (!user) throw new Error('no user')
    req.user = user
    next()
  } catch { res.status(401).json({ detail: 'Please sign in again.' }) }
}

const attempts = new Map()
function router(express) {
  const r = express.Router()
  r.get('/config', (_req, res) => res.json({ auth_required: cfg.AUTH_REQUIRED }))
  r.post('/login', async (req, res) => {
    const ip = req.ip
    const fails = (attempts.get(ip) || []).filter((t) => Date.now() - t < 900000)
    if (fails.length >= 8) return res.status(429).json({ detail: 'Too many attempts. Try again in a few minutes.' })
    const { email = '', password = '' } = req.body || {}
    const user = await db('app_users').where({ email: String(email).trim().toLowerCase() }).first()
    if (!user || !(await verifyPassword(String(password), user.password_hash))) {
      attempts.set(ip, [...fails, Date.now()])
      return res.status(401).json({ detail: 'Incorrect email or password.' })
    }
    attempts.delete(ip)
    res.json({ token: makeToken(user), user: { email: user.email, name: user.name, role: user.role } })
  })
  r.get('/me', requireUser, (req, res) => res.json(req.user ? { email: req.user.email, name: req.user.name, role: req.user.role } : { email: 'local', name: 'Local user', role: 'admin' }))
  return r
}
module.exports = { ensureAdmin, requireUser, router, hashPassword, verifyPassword }
