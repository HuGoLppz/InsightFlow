/** Entrar y salir (D33), con la API y la base de datos de verdad. */

import { expect, test } from '@playwright/test'
import { ana, logIn } from './helpers.ts'

test('con una contraseña equivocada no entra y lo dice', async ({ page }) => {
  await logIn(page, ana, 'no-es-la-contraseña')

  await expect(page.getByRole('alert')).toHaveText('El email o la contraseña no son correctos.')
  await expect(page.getByRole('heading', { name: 'Inicia sesión' })).toBeVisible()
})

test('entra, ve sus empresas y, al cerrar la sesión, vuelve al login', async ({ page, context }) => {
  await logIn(page, ana)

  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()
  await expect(page.getByRole('link', { name: /Tienda Centro \(pruebas\)/ })).toBeVisible()
  await expect(page.getByText(`Has entrado como ${ana.email}`)).toBeVisible()
  // La sesión va en una cookie que el JavaScript de la página no puede leer (T33).
  const cookie = (await context.cookies()).find((c) => c.name === 'insightflow_session')
  expect(cookie?.httpOnly).toBe(true)

  await page.getByRole('button', { name: 'Cerrar sesión' }).click()

  await expect(page.getByRole('heading', { name: 'Inicia sesión' })).toBeVisible()
  // Recargar no la recupera: la API la ha cerrado.
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Inicia sesión' })).toBeVisible()
})
