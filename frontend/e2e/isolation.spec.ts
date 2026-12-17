/**
 * Aislamiento entre empresas (D14): un usuario no ve nada de una empresa ajena,
 * ni en la lista, ni entrando por su dirección, ni pidiéndolo a la API.
 */

import { expect, test } from '@playwright/test'
import { ana, bruno, logIn } from './helpers.ts'

test('solo ve sus empresas', async ({ page }) => {
  await logIn(page, bruno)

  await expect(page.getByRole('link', { name: /Otra tienda \(pruebas\)/ })).toBeVisible()
  await expect(page.getByRole('link', { name: /Tienda Centro/ })).toHaveCount(0)
})

test('una empresa ajena por su dirección es como una que no existe', async ({ page }) => {
  await logIn(page, bruno)
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()

  await page.goto(`/empresas/${ana.company.id}`)

  await expect(page.getByText('Esta empresa no existe o no tienes acceso a ella.')).toBeVisible()
  await expect(page.getByText(ana.company.name)).toHaveCount(0)
})

test('la API no le da datos de una empresa ajena', async ({ page }) => {
  await logIn(page, bruno)
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()

  // Con la cookie de su sesión, la misma que usa la aplicación.
  const foreign = await page.request.get(`/api/companies/${ana.company.id}/imports`)
  const own = await page.request.get(`/api/companies/${bruno.company.id}/imports`)

  expect(foreign.status()).toBe(404)
  expect(own.status()).toBe(200)
})
