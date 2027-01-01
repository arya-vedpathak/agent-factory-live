let CURRENCY = 'INR'
export const setCurrency = (c) => { CURRENCY = c || 'INR' }
const locale = () => (CURRENCY === 'INR' ? 'en-IN' : 'en-US')
export const money = (v) => (v == null || v === '' ? '—' : new Intl.NumberFormat(locale(), { style: 'currency', currency: CURRENCY, maximumFractionDigits: 2 }).format(Number(v)))
export const compact = (v) => new Intl.NumberFormat(locale(), { notation: 'compact', maximumFractionDigits: 1 }).format(Number(v) || 0)
export const num = (v) => new Intl.NumberFormat(locale(), { maximumFractionDigits: 2 }).format(Number(v) || 0)
export function fmtField(f, v) {
  if (v == null || v === '') return '—'
  switch (f.type) {
    case 'money': return money(v)
    case 'percent': return `${num(v)}%`
    case 'int': case 'float': return num(v)
    case 'bool': return v ? 'Yes' : 'No'
    case 'date': { const d = new Date(v + 'T00:00'); return isNaN(d) ? v : d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) }
    case 'datetime': { const d = new Date(v); return isNaN(d) ? v : d.toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) }
    default: return String(v)
  }
}
export const fmtKpi = (format, v) => (format === 'money' ? compactMoney(v) : format === 'percent' ? `${num(v)}%` : compact(v))
function compactMoney(v) { return new Intl.NumberFormat(locale(), { style: 'currency', currency: CURRENCY, notation: 'compact', maximumFractionDigits: 1 }).format(Number(v) || 0) }
const PALETTE = ['#4f46e5', '#0ea5e9', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#ec4899', '#64748b', '#84cc16']
export const colorFor = (i) => `var(--c${i % 8}, ${PALETTE[i % PALETTE.length]})`
export function badgeColor(value, options) {
  const i = Math.max(0, options.indexOf(value))
  return colorFor(i)
}
