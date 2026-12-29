/**
 * La aplicación en un móvil y en una tablet (T51), con sus tamaños de verdad: la
 * navegación de cada uno, que nada se salga de la pantalla y el modo oscuro.
 */

import { expect, test, type Page } from '@playwright/test'
import { ana, logInToCompany } from './helpers.ts'

const BAR = ['Hoy', 'Ventas', 'Productos', 'Clientes']
/** Las de «Más», con el título de cada una. */
const MORE = [
  ['Informe del mes', 'Informe del mes'], ['Informes a medida', 'Informes a medida'], ['Impuestos', 'Impuestos'],
  ['Importar', 'Importar un archivo de ventas'], ['Cargas', 'Cargas'], ['Cuadrar con tu programa', 'Cuadrar con tu programa'],
  ['Empresa', 'Empresa'], ['Objetivos', 'Objetivos'], ['Archivos', 'Archivos'],
  ['Conexiones', 'Conexiones'], ['Miembros', 'Miembros'], ['Copia y borrado', 'Copia y borrado'], ['Ayuda', 'Ayuda'],
]

/** Lo que sobra a la derecha: con 0, la página no se desplaza de lado. */
function overflow(page: Page) {
  return page.evaluate<number>('document.documentElement.scrollWidth - document.documentElement.clientWidth')
}

test.describe('en un móvil', () => {
  test.use({ viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true })

  test('se llega a todas las secciones con la barra de abajo y «Más», y ninguna se sale', async ({ page }) => {
    await logInToCompany(page, ana)
    const bar = page.getByRole('navigation', { name: 'Secciones' })
    for (const section of BAR) {
      await bar.getByRole('link', { name: section }).click()
      // Esta empresa no tiene tiendas en sus ventas: «Ventas» empieza por «Países».
      await expect(page.getByRole('heading', { level: 1 })).toContainText(section === 'Ventas' ? 'Países' : section)
      expect(await overflow(page), section).toBeLessThanOrEqual(0)
    }
    for (const [section, title] of MORE) {
      await bar.getByRole('button', { name: 'Más' }).click()
      const sheet = page.getByRole('dialog', { name: 'Más' })
      await sheet.getByRole('link', { name: section, exact: true }).click()
      await expect(sheet).toHaveCount(0)
      await expect(page.getByRole('heading', { level: 1 })).toContainText(title)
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

test('en una tablet, las cinco secciones están arriba y lo demás, en «Más»', async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 1024 })
  await logInToCompany(page, ana)
  await expect(page.getByRole('navigation', { name: 'Secciones' }).getByRole('link')).toHaveCount(5)
  await page.getByRole('button', { name: 'Más', exact: true }).click()
  await page.getByRole('dialog', { name: 'Más' }).getByRole('link', { name: 'Empresa', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Empresa' })).toBeVisible()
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
