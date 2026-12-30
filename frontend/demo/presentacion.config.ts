/**
 * Las imágenes y las cifras de la página de presentación (T53, D136).
 *
 * Igual que las pruebas de punta a punta (playwright.config.ts), pero con «Lindera Moda», la
 * marca inventada de docs/DEMO.md, con ventas hasta ayer. Tarda unos 2 minutos.
 *
 * Desde frontend/, con los contenedores levantados:
 *
 *     npm run demo:presentacion
 */

import { defineConfig } from '@playwright/test'
import base from '../playwright.config.ts'

type Server = { command: string, [key: string]: unknown }

const yesterday = new Date(Date.now() - 24 * 60 * 60_000).toLocaleDateString('sv-SE', { timeZone: 'Europe/Madrid' })

export default defineConfig({
  ...base,
  testDir: import.meta.dirname,
  testMatch: 'presentacion.spec.ts',
  timeout: 10 * 60_000,
  reporter: 'list',
  outputDir: '../e2e-results/presentacion',
  webServer: (base.webServer as Server[]).map((server, i) => i === 0
    ? {
        ...server, timeout: 5 * 60_000,
        command: `${server.command} --seed ../frontend/demo/seed.json --lindera ${yesterday}`,
      }
    : server),
})
