/**
 * Capturas de la demostración (PROGRESS, entrada 50): las de docs/screenshots/.
 *
 * Igual que las pruebas de punta a punta (playwright.config.ts), pero con los datos
 * de demo/seed.json: una empresa de demostración que importa Online Retail completo,
 * un conjunto de datos público. Tarda unos 3 minutos, casi todo en la importación.
 *
 * Desde frontend/, con los contenedores levantados y Online Retail descargado en
 * backend/sample-data/raw/ (ver backend/sample-data/README.md):
 *
 *     npm run demo:capturas
 */

import { defineConfig } from '@playwright/test'
import base from '../playwright.config.ts'

type Server = { command: string, [key: string]: unknown }

export default defineConfig({
  ...base,
  testDir: import.meta.dirname,
  testMatch: 'capturas.spec.ts',
  timeout: 15 * 60_000,
  reporter: 'list',
  outputDir: '../e2e-results/demo',
  use: {
    ...base.use, viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1,
    // Sin animaciones: con el equipo ocupado, una captura salió con el gráfico aún vacío.
    contextOptions: { reducedMotion: 'reduce' },
  },
  webServer: (base.webServer as Server[]).map((server, i) => i === 0
    ? { ...server, command: `${server.command} --seed ../frontend/demo/seed.json` }
    : server),
})
