/**
 * La aplicación en un móvil y en una tablet (T51), con sus tamaños de verdad: la
 * navegación de cada uno, que nada se salga de la pantalla y el modo oscuro.
 */

import { expect, test, type Page } from '@playwright/test'
import { ana, logInToCompany } from './helpers.ts'

const SECTIONS = ['Panel', 'Productos', 'Clientes', 'Devoluciones']
const MORE = ['Avisos', 'Existencias', 'Países', 'Horarios', 'Informe del mes', 'Informes a medida', 'Impuestos', 'Cargas', 'Importar', 'Miembros', 'Ajustes', 'Ayuda']

/** Lo que sobra a la derecha: con 0, la página no se desplaza de lado. */
function overflow(page: Page) {
  return page.evaluate<number>('document.documentElement.scrollWidth - document.documentElement.clientWidth')
}

test.describe('en un móvil', () => {
  test.use({ viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true })

  test('se llega a todas las secciones con la barra de abajo y «Más», y ninguna se sale', async ({ page }) => {
    await logInToCompany(page, ana)
    const bar = page.getByRole('navigation', { name: 'Secciones' })
    for (const section of SECTIONS) {
      await bar.getByRole('link', { name: section }).click()
      await expect(page.getByRole('heading', { level: 1 })).toContainText(section)
      expect(await overflow(page), section).toBeLessThanOrEqual(0)
    }
    for (const section of MORE) {
      await bar.getByRole('button', { name: 'Más' }).click()
      const sheet = page.getByRole('dialog', { name: 'Más' })
      await sheet.getByRole('link', { name: section }).click()
      await expect(sheet).toHaveCount(0)
      await expect(page.getByRole('heading', { level: 1 })).toContainText(section)
      expect(await overflow(page), section).toBeLessThanOrEqual(0)
    }
  })

  test('la sesión se cierra desde «Más»', async ({ page }) => {
    await logInToCompany(page, ana)
    await page.getByRole('button', { name: 'Más' }).click()
    await page.getByRole('dialog', { name: 'Más' }).getByRole('button', { name: 'Cerrar sesión' }).click()
    await expect(page.getByRole('heading', { name: 'Inicia sesión' })).toBeVisible()
  })
})

test('en una tablet, todas las secciones están en la barra lateral', async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 1024 })
  await logInToCompany(page, ana)
  const rail = page.getByRole('navigation', { name: 'Secciones' })
  await expect(rail.getByRole('link')).toHaveCount(SECTIONS.length + MORE.length)
  await rail.getByRole('link', { name: 'Ajustes' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Ajustes' })).toBeVisible()
  expect(await overflow(page)).toBeLessThanOrEqual(0)
})

test('el modo oscuro sigue al del sistema', async ({ page }) => {
  const background = () => page.evaluate<string>('getComputedStyle(document.body).backgroundColor')
  await page.emulateMedia({ colorScheme: 'light' })
  await page.goto('/')
  await expect.poll(background).toBe('rgb(244, 246, 249)')
  await page.emulateMedia({ colorScheme: 'dark' })
  await expect.poll(background).toBe('rgb(14, 18, 24)')
})
