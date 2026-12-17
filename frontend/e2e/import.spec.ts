/**
 * Importar el archivo del TPV, confirmarlo, ver sus cifras y revertirlo, con la
 * API, el trabajador y la base de datos de verdad.
 *
 * Las cifras esperadas salen del archivo, no de la API: las líneas que se importan
 * y sus importes son los de los tests del backend (test_tpv_tienda_cases.py), y con
 * ellas se calculan los indicadores según sus definiciones (D1).
 *
 *   Ventas: 19,6694 + 1.187,0192 + 13,2231 + 10,2479 + 10,2479 = 1.240,4075
 *   Devolución −10,2479, anulación −30,7438 (3 × 12,40 / 1,21), vale −2,4793
 *   Ventas netas: 1.196,9365 → 1.196,94 EUR
 *   Pedidos: tickets con alguna venta (T1001, T1007, T1012, T1013) = 4
 *   Unidades: vendidas 2 + 1 + 2 + 1 + 1 = 7, menos 3 anuladas y 1 devuelta = 3
 *   Importe medio por pedido: 1.196,9365 / 4 = 299,23 EUR
 *
 * Los pasos dependen unos de otros (la carga que se confirma es la que se revierte),
 * así que van en orden y en la misma página.
 */

import { expect, test, type Page } from '@playwright/test'
import { ana, logInToCompany, TPV_FILE } from './helpers.ts'

test.describe.configure({ mode: 'serial' })

let page: Page

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  await logInToCompany(page, ana)
})

test.afterAll(async () => {
  await page.close()
})

/** Una sección, desde el menú de la barra lateral. */
async function goTo(section: string) {
  await page.getByRole('navigation', { name: 'Secciones' }).getByRole('link', { name: section, exact: true }).click()
}

test('sin cargas confirmadas, el panel está vacío', async () => {
  await expect(page.getByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeVisible()
})

test('importa el archivo del TPV y lo deja pendiente de revisar', async () => {
  await goTo('Importar')
  await page.getByRole('button', { name: 'Crear el perfil «Ejemplo ficticio: TPV de tienda»' }).click()
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(TPV_FILE)
  await page.getByRole('button', { name: 'Subir archivo' }).click()

  // El trabajador la procesa en segundo plano; la página consulta su estado.
  await expect(page.getByText('Pendiente de revisar', { exact: true })).toBeVisible({ timeout: 30_000 })
  const rows = page.getByRole('table', { name: 'Filas del archivo' })
  // Una fila por concepto: su cabecera y su cifra.
  await expect(rows.getByRole('row')).toHaveText([
    'Leídas16', 'Importadas9', 'Con advertencias (importadas)2', 'Con errores (no importadas)6',
    'Descartadas: vacías0', 'Descartadas: copias con el mismo identificador de línea1',
  ])
})

test('al confirmarla, el panel muestra sus cifras', async () => {
  await page.getByRole('button', { name: 'Confirmar la carga' }).click()
  await expect(page.getByText('Carga confirmada: sus líneas ya cuentan en los análisis.')).toBeVisible()

  await goTo('Panel general')
  const eur = page.getByRole('region', { name: 'Ventas en EUR' })
  const kpi = (name: string, value: string) =>
    expect(eur.getByRole('group', { name }).getByText(value, { exact: true })).toBeVisible()
  await kpi('Ventas netas', '1.196,94')
  await kpi('Pedidos', '4')
  await kpi('Unidades vendidas', '3')
  await kpi('Importe medio por pedido', '299,23')
})

test('«Clientes» muestra los clientes de la carga', async () => {
  await goTo('Clientes')

  await expect(page.getByRole('heading', { name: 'Clientes en EUR' })).toBeVisible()
  const customers = page.getByRole('table', { name: 'Clientes en EUR, por identificador' })
  await expect(customers.getByRole('cell', { name: 'C-001', exact: true })).toBeVisible()
})

test('al revertirla, sus ventas dejan de contar en el panel', async () => {
  await goTo('Cargas')
  await page.getByRole('link', { name: 'tpv_tienda_cases.csv' }).click()
  await page.getByRole('button', { name: 'Revertir la carga' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Revertir la carga' }).click()
  await expect(page.getByText('Carga revertida: sus líneas ya no cuentan en los análisis.')).toBeVisible()

  await goTo('Panel general')
  await expect(page.getByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeVisible()
})
