// CSV helpers for import / export (RFC 4180 quoting, Excel-friendly UTF-8 BOM).
export function toCSV(headers, rows) {
  const q = (v) => { if (v == null) return ''; const s = typeof v === 'object' ? JSON.stringify(v) : String(v); return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s }
  return [headers.map(q).join(','), ...rows.map((r) => r.map(q).join(','))].join('\r\n')
}
export function parseCSV(text) {
  const rows = []; let row = []; let cell = ''; let inQ = false
  text = String(text || '').replace(/^﻿/, '')
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (inQ) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++ } else if (c === '"') inQ = false; else cell += c }
    else if (c === '"') inQ = true
    else if (c === ',' || c === ';' && !text.slice(0, 2000).includes(',')) { row.push(cell); cell = '' }
    else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; row.push(cell); cell = ''; if (row.some((x) => x !== '')) rows.push(row); row = [] }
    else cell += c
  }
  row.push(cell); if (row.some((x) => x !== '')) rows.push(row)
  return rows
}
export function download(name, content, type = 'text/csv;charset=utf-8') {
  const blob = new Blob([type.startsWith('text/csv') ? '﻿' + content : content], { type })
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name
  document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove() }, 500)
}
const norm = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]/g, '')
// Best guess of which column feeds which field (by name / label, ignoring case, spaces and punctuation).
export function autoMap(headers, fields) {
  const map = {}
  for (const f of fields) {
    const keys = [norm(f.name), norm(f.label), norm(f.name.replace(/_id$/, ''))]
    const i = headers.findIndex((h) => keys.includes(norm(h))) >= 0 ? headers.findIndex((h) => keys.includes(norm(h))) : headers.findIndex((h) => norm(h) && keys.some((k) => k.includes(norm(h)) || norm(h).includes(k)))
    if (i >= 0 && !Object.values(map).includes(i)) map[f.name] = i
  }
  return map
}
