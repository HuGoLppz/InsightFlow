/** Empresa de ejemplo (D92): se crea con un clic, sale llena, no admite archivos y se borra al momento. */

import { expect, test } from '@playwright/test'
import { carla, logIn } from './helpers.ts'

test('la empresa de ejemplo se crea, se consulta y se borra', async ({ page }) => {
  await logIn(page, carla)
  await page.getByRole('button', { name: /empresa de ejemplo/i }).click()

  await expect(page.getByRole('heading', { name: 'Panel general' })).toBeVisible()
  await expect(page.getByText('Los datos de esta empresa son inventados.')).toBeVisible()
  await expect(page.getByRole('group', { name: 'Margen en EUR' })).toContainText(/\d+,\d\s%/)
  await expect(page.getByRole('link', { name: 'ventas-de-ejemplo.csv' })).toBeVisible()

  // Nadie mete datos en ella: ni en su menú ni entrando por la dirección.
  await page.goto(`${new URL(page.url()).pathname}/importar`)
  await expect(page.getByLabel(/Archivo/)).toHaveCount(0)

  await page.getByRole('link', { name: 'Panel general', exact: true }).click()
  await page.getByRole('button', { name: 'Borrar la de ejemplo' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Borrar' }).click()
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()
  await expect(page.getByRole('link', { name: /Tienda de ejemplo/ })).toHaveCount(0)
})
