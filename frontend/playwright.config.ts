/**
 * Pruebas de punta a punta (T34): la aplicación entera en un navegador real.
 *
 * Playwright arranca, antes de las pruebas:
 *   - el backend de pruebas (backend/scripts/e2e_backend.py): reconstruye la base de
 *     datos de tests, crea los datos de e2e/seed.json y arranca la API (puerto 8001)
 *     y el trabajador;
 *   - un Vite aparte (puerto 5174) que reenvía /api a esa API.
 *
 * Nunca usa la base de datos de trabajo ni los procesos de desarrollo (8000 y 5173),
 * que pueden seguir abiertos. Comparte la base de datos con pytest: no se ejecutan
 * las dos cosas a la vez.
 *
 * Desde frontend/, con los contenedores levantados: npm run e2e
 */

import { defineConfig, devices } from '@playwright/test'
import path from 'node:path'

// Se cambian para pasarlas a la vez que la demostración, que usa los mismos.
const API_PORT = Number(process.env.E2E_API_PORT ?? 8001)
const APP_PORT = Number(process.env.E2E_APP_PORT ?? 5174)
const backendDir = path.resolve(import.meta.dirname, '..', 'backend')
// El Python del entorno virtual del backend; E2E_PYTHON lo cambia.
const python = process.env.E2E_PYTHON ?? path.join(
  backendDir, '.venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python')

export default defineConfig({
  testDir: './e2e',
  // Las pruebas comparten la base de datos: una detrás de otra.
  workers: 1,
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'e2e-report' }]],
  outputDir: 'e2e-results',
  use: {
    baseURL: `http://localhost:${APP_PORT}`,
    locale: 'es-ES',
    timezoneId: 'Europe/Madrid',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  // El Chrome instalado en el equipo: no hay que descargar ningún navegador.
  // E2E_BROWSER_CHANNEL lo cambia (msedge), o lo deja vacío para usar el Chromium
  // de Playwright, que antes se descarga con «npx playwright install chromium».
  projects: [{
    name: 'chrome',
    use: { ...devices['Desktop Chrome'], channel: process.env.E2E_BROWSER_CHANNEL ?? 'chrome' },
  }],
  webServer: [
    {
      command: `"${python}" scripts/e2e_backend.py --port ${API_PORT} --app-url http://localhost:${APP_PORT}`,
      cwd: backendDir,
      url: `http://127.0.0.1:${API_PORT}/health`,
      // Siempre uno nuevo: cada ejecución empieza con la base de datos recién creada.
      reuseExistingServer: false,
      timeout: 120_000,
      stdout: 'pipe',
    },
    {
      // --bypass-lock: Vite se niega a arrancar si ya hay otro de este proyecto (el de
      // desarrollo, en el 5173); este es aparte y no comparte nada con él.
      command: `npm run dev -- --port ${APP_PORT} --strictPort --bypass-lock`,
      url: `http://localhost:${APP_PORT}`,
      reuseExistingServer: false,
      // El correo de contacto de la presentación, inventado: así no depende del .env de cada equipo.
      env: { API_PROXY_TARGET: `http://127.0.0.1:${API_PORT}`, VITE_CONTACT_EMAIL: 'hola@insightflow.example' },
      timeout: 60_000,
    },
  ],
})
