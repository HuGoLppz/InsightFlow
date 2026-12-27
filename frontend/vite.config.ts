import react from '@vitejs/plugin-react'
import { createHash } from 'node:crypto'
import { readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import type { Plugin } from 'vite'
import { defineConfig } from 'vitest/config'
import { stampVersion } from './src/pwa/version.ts'

/** D117: la versión de `sw.js` sale de lo publicado, así que cada publicación trae la suya. */
function serviceWorkerVersion(): Plugin {
  let out = ''
  return {
    name: 'service-worker-version',
    apply: 'build',
    configResolved(config) { out = resolve(config.root, config.build.outDir) },
    async closeBundle() {
      const hash = createHash('sha256')
      // index.html nombra lo compilado con su huella; los otros dos no la llevan.
      for (const name of ['index.html', 'offline.html', 'icons/icon-192.png']) {
        hash.update(await readFile(resolve(out, name)))
      }
      const file = resolve(out, 'sw.js')
      const source = await readFile(file, 'utf8')
      await writeFile(file, stampVersion(source, hash.digest('hex').slice(0, 12)))
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), serviceWorkerVersion()],
  // El .env es el de la raíz, el mismo del backend. A la página solo llegan las variables que
  // empiezan por VITE_; las demás, como las contraseñas, no salen de ahí.
  envDir: '..',
  server: {
    // En desarrollo, el navegador solo habla con Vite: /api/... se reenvía a la API
    // (uvicorn en el puerto 8000). Así no hace falta CORS (tarea 4.1). Las pruebas
    // de punta a punta usan otra API, con API_PROXY_TARGET (T34).
    proxy: {
      '/api': {
        target: process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  test: {
    environment: 'jsdom',
    // Las pruebas de e2e/ son de Playwright, no de Vitest.
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['./src/test/setup.ts'],
  },
})
