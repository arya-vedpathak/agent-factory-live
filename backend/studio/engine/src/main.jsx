import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
import { createLocalAdapter } from './local'
import { createRestAdapter } from './rest'
import './styles.css'

function boot() {
  const cfg = window.__ENGINE__ || { mode: 'rest' }
  const adapter = cfg.mode === 'local' ? createLocalAdapter(cfg.blueprint, cfg.seed) : createRestAdapter(cfg.base || '')
  createRoot(document.getElementById('root')).render(<App adapter={adapter} preview={cfg.mode === 'local'} />)
}
boot()
