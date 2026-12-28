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

  const home = new URL(page.url()).pathname

  // Las tallas y colores de un modelo, con sus existencias (D124).
  await page.goto(`${home}/productos?ver=modelos`)
  await page.getByRole('button', { name: 'Ver las tallas y colores de Taza Arena' }).click()
  const variants = page.getByRole('table', { name: /^Tallas y colores de Taza Arena/ })
  await expect(variants.getByRole('row')).toHaveCount(6)
  await expect(variants.getByRole('columnheader', { name: 'Existencias' })).toBeVisible()

  // Cada promoción, con los pedidos en los que se usó (D123).
  await page.goto(`${home}/devoluciones?ver=promociones`)
  await expect(page.getByRole('table', { name: /^Promociones en EUR/ })).toContainText('BIENVENIDA10')
  await expect(page.getByText(/pedidos llevaron alguna promoción/)).toBeVisible()

  // El objetivo de una tienda, sin poner ninguno a la empresa (D122).
  await page.goto(`${home}/ajustes`)
  const targets = page.getByRole('region', { name: 'Objetivos de ventas' })
  await targets.getByLabel('Objetivo de').selectOption({ index: 1 })
  await expect(targets.getByRole('textbox')).toHaveCount(12)
  for (const month of await targets.getByRole('textbox').all()) await month.fill('1000')
  await targets.getByRole('button', { name: 'Guardar los objetivos' }).click()
  await expect(targets.getByText('Objetivos guardados.')).toBeVisible()
  await expect(targets.getByText('La empresa no tiene objetivos este año en EUR.')).toBeVisible()
  await page.goto(home)
  await expect(page.getByRole('region', { name: 'Por tienda' }).getByRole('progressbar')).toHaveCount(1)

  // Nadie mete datos en ella: ni en su menú ni entrando por la dirección.
  await page.goto(`${home}/importar`)
  await expect(page.getByLabel(/Archivo/)).toHaveCount(0)

  await page.getByRole('link', { name: 'Panel general', exact: true }).click()
  await page.getByRole('button', { name: 'Borrar la de ejemplo' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Borrar' }).click()
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()
  await expect(page.getByRole('link', { name: /Tienda de ejemplo/ })).toHaveCount(0)
})
