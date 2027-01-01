import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
export default defineConfig({
  plugins: [react()],
  define: { 'process.env.NODE_ENV': '"production"' },
  build: { lib: { entry: 'src/main.jsx', name: 'StudioEngine', formats: ['iife'], fileName: () => 'engine.iife.js' }, outDir: 'dist', emptyOutDir: true, cssCodeSplit: false, minify: true },
})
