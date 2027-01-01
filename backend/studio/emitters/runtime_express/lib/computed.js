// Safe formula evaluator (no eval): numbers, field names, + - * / and parentheses.
function evaluate(expr, vars) {
  const re = /\s*(\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*|[-+*/()])/y
  const toks = []
  let m
  while (re.lastIndex < expr.length && (m = re.exec(expr))) toks.push(m[1])
  let i = 0
  const peek = () => toks[i]
  const next = () => toks[i++]
  const factor = () => {
    const t = next()
    if (t === '(') { const v = sum(); next(); return v }
    if (/^\d/.test(t)) return parseFloat(t)
    const v = Number(vars[t]); return Number.isFinite(v) ? v : 0
  }
  const term = () => { let v = factor(); while (peek() === '*' || peek() === '/') { const op = next(); const r = factor(); v = op === '*' ? v * r : (r === 0 ? 0 : v / r) } return v }
  const sum = () => { let v = term(); while (peek() === '+' || peek() === '-') { const op = next(); const r = term(); v = op === '+' ? v + r : v - r } return v }
  return sum()
}
function roundFor(type, v) {
  if (!Number.isFinite(v)) return 0
  if (type === 'int') return Math.round(v)
  if (type === 'float') return Math.round(v * 10000) / 10000
  return Math.round(v * 100) / 100
}
module.exports = { evaluate, roundFor }
