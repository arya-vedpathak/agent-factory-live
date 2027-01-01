import fs from 'fs'
const d = new URL('../dist/', import.meta.url).pathname
const css = fs.readdirSync(d).find((f) => f.endsWith('.css'))
if (css && css !== 'engine.css') fs.renameSync(d + css, d + 'engine.css')
console.log('engine bundle:', fs.statSync(d + 'engine.iife.js').size, 'bytes')
