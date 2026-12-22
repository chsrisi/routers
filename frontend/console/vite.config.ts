import { defineConfig } from 'vitest/config'
import vue from '@vitejs/plugin-vue'
import { readFileSync } from 'node:fs'

// In development the API is proxied to a local backend, so the app stays same-origin as in
// production (nginx). Everything of the backend lives under /api.
const backend = process.env.RT_BACKEND ?? 'http://127.0.0.1:8000'
const version = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8')).version as string

export default defineConfig({
  base: '/',
  plugins: [vue()],
  define: { __CONSOLE_VERSION__: JSON.stringify(version) },
  server: { proxy: { '/api': { target: backend, ws: true } } },
  test: { environment: 'jsdom', setupFiles: ['src/test-setup.ts'] },
})
