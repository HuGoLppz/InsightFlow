import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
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
