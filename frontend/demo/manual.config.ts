/**
 * Capturas del manual de uso (docs/manuals/). Como demo.config.ts, con más resolución:
 * se imprimen. Solo se ejecuta al actualizar los PDFs, y solo si el usuario lo pide
 * (docs/AGENTS.md §2).
 *
 *     npx playwright test --config demo/manual.config.ts
 */

import { defineConfig } from '@playwright/test'
import demo from './demo.config.ts'

export default defineConfig({
  ...demo,
  testMatch: 'manual.spec.ts',
  outputDir: '../e2e-results/manual',
  // En el proyecto, no en «use»: el dispositivo de la configuración base manda sobre «use».
  // Con 880 de alto cabe la barra lateral entera.
  projects: demo.projects!.map((project) => ({
    ...project, use: { ...project.use, viewport: { width: 1200, height: 880 }, deviceScaleFactor: 1.5 },
  })),
})
