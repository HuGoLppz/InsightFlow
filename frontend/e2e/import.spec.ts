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
 * Por país (D36, con los descuentos, como el panel):
 *   Francia 1.187,02 (99,2 %); España 19,6694 + 13,2231 − 10,2479 − 2,4793 = 20,17;
 *   Reino Unido 10,25 y Narnia (sin código ISO) 10,25, que empatan y van por su clave;
 *   Portugal −30,74 (la anulación).
 * Por producto (D34, sin el vale de descuento de −2,48):
 *   Libro de arte 1.187,02 (1 unidad); Taza 13,22 (2); Camiseta básica
 *   19,6694 − 10,2479 − 30,7438 + 10,2479 + 10,2479 = −0,83 (2 − 1 − 3 + 1 + 1 = 0).
 *   Suman 1.199,42, y con el vale, 1.196,94: las ventas netas del panel.
 *   Solo en España: Taza 13,22 y Camiseta básica 19,6694 − 10,2479 = 9,42.
 * Clientes nuevos y recurrentes (D37): los datos empiezan el 14/06/2025, dentro del
 *   periodo, así que los 3 clientes con alguna venta son nuevos: C-001 (19,6694 + 1.187,0192),
 *   C-005 (13,2231) y C-009 (10,2479 + 10,2479), 1.240,41 EUR. C-002 solo devuelve y
 *   C-003 solo tiene el vale y un pedido pendiente: no entran.
 * Orden y distribución de los clientes (D50 a D52): por ventas netas, C-001 (1.206,69),
 *   C-009 (20,50) y C-005 (13,22). C-009 tiene 2 pedidos (el 33,3 % de los clientes y
 *   20,50 / 1.240,41 = 1,7 % de las ventas); los otros dos, 1 (66,7 % y 98,3 %).
 *
 * Los pasos dependen unos de otros (la carga que se confirma es la que se revierte),
 * así que van en orden y en la misma página.
 */

import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { ana, chooseComparison, filterBy, logInToCompany, openScreen, TPV_FILE } from './helpers.ts'

test.describe.configure({ mode: 'serial' })

let page: Page

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  await logInToCompany(page, ana)
})

test.afterAll(async () => {
  await page.close()
})

const goTo = (screen: string) => openScreen(page, screen)

test('sin cargas confirmadas, el panel está vacío', async () => {
  await expect(page.getByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeVisible()
})

test('importa el archivo del TPV y lo deja pendiente de revisar', async () => {
  await goTo('Importar')
  // Primero el archivo: la API lo lee y comprueba los perfiles (aún no hay ninguno).
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(TPV_FILE)
  await expect(page.getByText('CSV · 13 columnas · 16 filas')).toBeVisible()
  await page.getByRole('button', { name: 'Continuar con «Ejemplo ficticio: TPV de tienda»' }).click()
  // Al crear el perfil ya se reconoce, y dice qué ventas trae antes de importarlo (D133).
  await expect(page.getByRole('heading', { name: 'Lo reconocemos: «Ejemplo ficticio: TPV de tienda»' })).toBeVisible()
  await expect(page.getByText(/1\.196,94/)).toBeVisible()
  await page.getByRole('button', { name: 'Importar estas ventas' }).click()

  // El trabajador la procesa en segundo plano; la página consulta su estado.
  await expect(page.getByText('Pendiente de revisar', { exact: true })).toBeVisible({ timeout: 30_000 })
  await page.getByText('Cómo se ha leído el archivo').click()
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

  await goTo('Hoy')
  const eur = page.getByRole('region', { name: 'Ventas en EUR' })
  const kpi = (name: string, value: string) =>
    expect(eur.getByRole('group', { name }).getByText(value, { exact: true })).toBeVisible()
  await kpi('Ventas netas', '1.196,94\u00a0€')
  await kpi('Pedidos', '4')
  await kpi('Unidades vendidas', '3')

  // El archivo solo tiene unos días: con el año anterior no hay comparación, y se dice (D74).
  await chooseComparison(page, 'Mismo periodo del año anterior')
  await expect(page.getByText(/no cubren entero el mismo periodo del año anterior/)).toBeVisible()
  await expect(page).toHaveURL(/comparar=anual/)
  await chooseComparison(page, 'Periodo anterior')
  await kpi('Ventas netas', '1.196,94\u00a0€')
  await kpi('Importe medio por pedido', '299,23\u00a0€')

  // Solo España (D67): 20,17, como en «Países».
  await filterBy(page, 'País', 'España')
  await kpi('Ventas netas', '20,17\u00a0€')
  await filterBy(page, 'País', 'Todos los países')
  await kpi('Ventas netas', '1.196,94\u00a0€')
})

test('«Clientes» muestra los clientes de la carga', async () => {
  await goTo('Clientes')

  await expect(page.getByRole('heading', { name: 'Clientes en EUR' })).toBeVisible()
  const customers = page.getByRole('table', { name: 'Clientes en EUR, de más a menos ventas netas' })
  await expect(customers.locator('tbody tr td:first-child')).toHaveText(['C-001', 'C-009', 'C-005'])
  // T55: se ordena pulsando la cabecera.
  await customers.getByRole('button', { name: 'Cliente', exact: true }).click()
  await expect(page.getByRole('table', { name: 'Clientes en EUR, por identificador' })
    .locator('tbody tr td:first-child')).toHaveText(['C-001', 'C-005', 'C-009'])

  // D43: la única línea sin cliente es la anulación de −30,74, que resta. Con cliente:
  // 1.196,94 + 30,74 = 1.227,68 de 1.196,94 de ventas netas, el 102,6 %, con su nota.
  const coverage = page.getByRole('region', { name: 'Ventas con cliente identificado' })
  await expect(coverage).toContainText(/102,6\s%/)
  await expect(coverage).toContainText('Pasa del 100 % porque las líneas sin cliente restan más de lo que suman')

  // Las otras dos vistas (D132).
  await page.getByRole('button', { name: 'A recuperar', exact: true }).click()
  // D76: con los datos de unos días, nadie ha comprado en tres días distintos.
  await expect(page.getByRole('region', { name: 'Clientes que se están perdiendo' }))
    .toContainText('Ningún cliente cumple la regla')

  // D121: sin datos de hace un año no se sabe quién compra menos, y nadie repite producto.
  await expect(page.getByRole('region', { name: 'Clientes que compran menos' }))
    .toContainText('Todavía no se puede saber: los datos empiezan el 14/06/2025')
  await expect(page.getByRole('region', { name: 'Productos que han dejado de pedir' }))
    .toContainText('Ningún cliente que siga comprando ha dejado de pedir un producto habitual')

  await page.getByRole('button', { name: 'Comportamiento', exact: true }).click()
  const distribution = page.getByRole('region', { name: 'Distribución de valor y actividad' })
  await expect(distribution).toContainText('hacen falta al menos 10 clientes')
  const orders = distribution.getByRole('table', { name: 'Actividad: pedidos en el periodo' })
  await expect(orders.getByRole('row', { name: /^1 pedido/ })).toHaveText(/2\s*66,7\s%\s*98,3\s%/)
  await expect(orders.getByRole('row', { name: /^2 pedidos/ })).toHaveText(/1\s*33,3\s%\s*1,7\s%/)

  // D77: los datos son de un solo mes, así que aún no se sabe cuántos vuelven.
  await expect(page.getByRole('region', { name: 'Cuántos clientes vuelven' }))
    .toContainText('hacen falta datos de más de un mes')

  const tenure = page.getByRole('region', { name: 'Clientes nuevos y recurrentes' })
  await expect(tenure).toContainText('Los datos empiezan el 14/06/2025, dentro del periodo')
  await expect(tenure.getByRole('group', { name: 'Nuevos' })).toContainText(/3\s*clientes · 100,0\s%/)
  await expect(tenure.getByRole('group', { name: 'Nuevos' })).toContainText(/1\.240,41\sEUR/)
  await expect(tenure.getByRole('group', { name: 'Recurrentes' })).toContainText(/0\s*clientes/)
})

test('«Países» reparte las ventas netas por país', async () => {
  await goTo('Países')

  const table = page.getByRole('table', { name: /Países con ventas en EUR/ })
  await expect(table.locator('tbody td:first-child')).toHaveText([
    /^Francia/, /^España/, /^Reino Unido/, /^Narnia\s*sin código ISO/, /^Portugal/,
  ])
  await expect(table.getByRole('row', { name: /Francia/ })).toContainText(/1\.187,02.*99,2/)
  await expect(table.getByRole('row', { name: /España/ })).toContainText('20,17')
  await expect(table.getByRole('row', { name: /Portugal/ })).toContainText('30,74')
  // Al lado, la evolución del primero de la lista.
  await expect(page.getByRole('region', { name: 'Francia', exact: true })
    .getByRole('heading', { name: 'Evolución de las ventas netas' })).toBeVisible()
})

test('«Productos» de un país, y de todos por unidades', async () => {
  const table = page.getByRole('table', { name: /Productos en EUR/ })
  const products = table.locator('tbody').getByRole('link')

  await page.getByRole('table', { name: /Países con ventas en EUR/ }).getByRole('link', { name: 'España' }).click()
  await page.getByRole('link', { name: 'Productos de España' }).click()
  await expect(page.getByRole('button', { name: 'Quitar el filtro «España»' })).toBeVisible()
  await expect(products).toHaveText(['Taza', 'Camiseta básica'])
  await expect(page.getByRole('table', { name: /Productos en EUR/ }).getByRole('row', { name: /Camiseta/ }))
    .toContainText('9,42')

  await filterBy(page, 'País', 'Todos los países')
  await expect(products).toHaveText(['Libro de arte', 'Taza', 'Camiseta básica'])
  const block = page.getByRole('region', { name: 'Productos en EUR' })
  await expect(block).toContainText(/1\.199,42\sEUR de ventas netas en 3 productos/)
  await expect(block).toContainText(/-2,48\sEUR/)

  // Con lo elegido al lado, la lista no tiene cabecera: se ordena con el selector.
  await page.getByRole('combobox', { name: /^Ordenar por/ }).selectOption({ label: 'Unidades' })
  await expect(products).toHaveText(['Taza', 'Libro de arte', 'Camiseta básica'])
})

test('exportar los productos descarga todas sus filas (D72)', async () => {
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('group', { name: 'Exportar productos en EUR' }).getByRole('button', { name: 'CSV' }).click(),
  ])

  expect(download.suggestedFilename()).toMatch(/^tienda-centro-pruebas_productos_eur_.*\.csv$/)
  const lines = readFileSync(await download.path(), 'utf-8').replace(/^\ufeff/, '').trim().split('\r\n')
  // En pantalla están por unidades, y el archivo va en el mismo orden.
  expect(lines[0]).toBe('Código;Producto;Unidades;Ventas netas;Moneda')
  expect(lines.slice(1).map((line) => line.split(';')[1])).toEqual(['Taza', 'Libro de arte', 'Camiseta básica'])
  const total = lines.slice(1).reduce((sum, line) => sum + Number(line.split(';')[3].replace(',', '.')), 0)
  expect(total).toBeCloseTo(1199.42, 2)
})

test('«Devoluciones» separa lo devuelto y lo anulado, y cuadra con el panel (D78)', async () => {
  await goTo('Devoluciones')
  const block = page.getByRole('region', { name: 'Devoluciones en EUR' })
  const tile = (name: string) => block.getByRole('group', { name, exact: true })

  // Sin IVA: 12,40 devueltos (T1002), 37,20 anulados (T1003) y el vale de 3,00 (T1004).
  await expect(tile('Devoluciones')).toContainText('10,25')
  await expect(tile('Anulaciones')).toContainText('30,74')
  await expect(tile('Descuentos')).toContainText('2,48')
  await expect(tile('Tasa de devolución')).toContainText('No disponible')     // Solo hay 5 ventas.
  await expect(block).toContainText(/Se vendió por 1\.240,41\sEUR.*quedan 1\.196,94\sEUR de ventas netas/)
  await expect(block).toContainText(/ya llevan restados 1,00\sEUR de descuentos en el precio/)
  await expect(page.locator('.bar-cancelled path').first()).toBeVisible()

  const rows = page.getByRole('table', { name: /Productos con devoluciones o descuentos en EUR/ }).locator('tbody tr')
  await expect(rows).toHaveText([/^Camiseta básica\s*A100 · 3 ventas\s*40,17\s*10,25\s*30,74\s*40,99\s*—\s*1,00$/])
  await page.getByRole('button', { name: 'Categorías' }).click()
  await expect(page.getByText(/no traen categoría/)).toBeVisible()

  // Solo España: la devolución, y no la anulación, que es de Portugal.
  await filterBy(page, 'País', 'España')
  await expect(tile('Anulaciones')).toContainText('0,00')
  await expect(tile('Devoluciones')).toContainText('10,25')

  await page.setViewportSize({ width: 390, height: 844 })
  await expect.poll(() => page.evaluate<number>('document.documentElement.scrollWidth')).toBeLessThanOrEqual(390)
  await page.setViewportSize({ width: 1280, height: 720 })
})

test('«Clientes» de un país solo cuenta sus compras', async () => {
  await goTo('Clientes')
  await filterBy(page, 'País', 'España')

  // De C-001, solo su compra en España (19,67) y no la de Francia.
  const customers = page.getByRole('table', { name: 'Clientes en EUR, de más a menos ventas netas' })
  await expect(customers.getByRole('row', { name: /C-001/ })).toContainText('19,67')
  await expect(customers.locator('tbody tr')).toHaveCount(2)
  await expect(page.getByText('Todo se calcula solo con las compras que cumplen el filtro')).toBeVisible()
})

test('la ficha de un cliente enseña toda su historia (D73)', async () => {
  // Desde «Clientes», aún solo con España.
  await page.getByRole('link', { name: 'C-001' }).click()

  await expect(page.getByRole('heading', { name: 'Cliente C-001' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Sus cifras' })).toContainText(/19,67\s€/)
  // Con todos los países, la misma cifra que en la lista: 1.206,69.
  await filterBy(page, 'País', 'Todos los países')
  await expect(page.getByRole('region', { name: 'Sus cifras' })).toContainText(/1\.206,69\s€/)
  // Empieza por la persona (D132): un solo día de compra, y sin grupo con tan pocos clientes.
  const person = page.getByRole('region', { name: 'Cada cuánto compra' })
  await expect(person.getByRole('heading')).toContainText('Ha comprado un solo día.')
  await expect(person).toContainText('hacen falta al menos 5 clientes')
  const documents = page.getByRole('table', { name: /Pedidos y devoluciones/ })
  // Sus dos líneas, la de España y la de Francia, son del mismo tique.
  await expect(documents.locator('tbody tr')).toHaveText([/^T1001\s*14\/06\/2025\s*Pedido\s*2\s*3\s*1\.206,69$/])

  await page.getByRole('link', { name: '← Clientes' }).click()
  await expect(page.getByRole('heading', { name: 'Clientes', exact: true })).toBeVisible()
})

test('al repetir el archivo avisa de las líneas repetidas, y descartarla no cambia el panel', async () => {
  await goTo('Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles({
    name: 'repetido.csv', mimeType: 'text/csv', buffer: readFileSync(TPV_FILE) })
  await page.getByRole('button', { name: 'Importar estas ventas' }).click()
  await page.getByRole('button', { name: 'Importarlo de todas formas' }).click()

  const warning = page.getByRole('region', { name: 'Líneas que ya están en otra carga' })
  await expect(warning).toContainText('9 de 9 líneas ya están en otra carga confirmada.', { timeout: 30_000 })
  await expect(warning.getByRole('link', { name: 'tpv_tienda_cases.csv' })).toBeVisible()

  await page.getByRole('button', { name: 'Descartar la carga' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Descartar la carga' }).click()
  await expect(page.getByText('Carga descartada: no cuenta en los análisis')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Confirmar la carga' })).toHaveCount(0)

  await goTo('Cargas')
  await expect(page.getByRole('row', { name: /repetido\.csv/ })).toContainText('Descartada')
  await goTo('Hoy')
  await expect(page.getByRole('region', { name: 'Ventas en EUR' }).getByRole('group', { name: 'Ventas netas' }))
    .toContainText('1.196,94')
})

test('al revertirla, sus ventas dejan de contar en el panel', async () => {
  await goTo('Cargas')
  await page.getByRole('link', { name: 'tpv_tienda_cases.csv' }).click()
  await page.getByRole('button', { name: 'Revertir la carga' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Revertir la carga' }).click()
  await expect(page.getByText('Carga revertida: sus líneas ya no cuentan en los análisis.')).toBeVisible()

  await goTo('Hoy')
  await expect(page.getByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeVisible()
})
