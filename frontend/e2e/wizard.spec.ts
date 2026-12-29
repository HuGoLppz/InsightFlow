/**
 * Crear un perfil desde cero con el asistente (InsightFlow.md §6.2), importar con
 * él un archivo de otra estructura y ver sus cifras, con la API, el trabajador y
 * la base de datos de verdad.
 *
 * El archivo (backend/sample-data/examples/tienda_online_cases.csv) tiene columnas
 * en inglés, fechas ISO, moneda, estado, categoría y región en columnas, y estas 7 filas:
 *   O-1001  2 × 8,50 = 17,00  Paid       venta
 *   O-1002  1 × 20,00 = 20,00 Paid       venta
 *   O-1003 −1 × 8,50 = −8,50  Paid       devolución: va en negativo (D38)
 *   O-1004  3 × 5,00 = 15,00  Paid       venta, sin cliente
 *   O-1005  2 × 20,00 = 40,00 Pending    «otra», con advertencia: aún no es venta (D41)
 *   O-1006  1 × 5,00 = −5,00  Cancelled  anulación, con el signo en negativo
 *   O-1007  30/02/2025                   error: la fecha no existe
 * Leídas 7, importadas 6, con error 1, con advertencias 1.
 * Ventas netas: 17 + 20 + 15 − 8,50 − 5 = 38,50 EUR. Pedidos con alguna venta: 3.
 * Por categoría: Clothing 20; sin categoría (los pósteres) 15 − 5 = 10; Home 17 − 8,50 = 8,50.
 * Unidades: 2 + 1 + 3 − 1 − 1 = 4. Importe medio: 38,50 / 3 = 12,83 EUR.
 */

import { expect, test, type Page } from '@playwright/test'
import { ana, logInToCompany, openScreen, SHOP_FILE } from './helpers.ts'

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

const column = (name: string) => page.getByRole('combobox', { name, exact: true })

test('lee el archivo y propone sus columnas para un perfil nuevo', async () => {
  await goTo('Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(SHOP_FILE)
  await expect(page.getByText('CSV · 12 columnas · 7 filas')).toBeVisible()
  await page.getByRole('radio', { name: /De otro programa/ }).check()
  await page.getByRole('button', { name: 'Decir qué es cada columna' }).click()

  // Sugerencias por el nombre de la columna (D39), marcadas para revisarlas.
  await expect(column('Date')).toHaveValue('transaction_date')
  await expect(column('Qty')).toHaveValue('quantity')
  await expect(column('Unit Price')).toHaveValue('unit_price')
  await expect(column('Currency')).toHaveValue('currency')
  await expect(column('Status')).toHaveValue('status')
  await expect(column('Category')).toHaveValue('product_category')
  await expect(column('Region')).toHaveValue('region')
  await expect(page.getByRole('row', { name: /^Date/ })).toContainText('Sugerida')
  // Los decimales y las fechas se deducen (D133): nada que contestar sobre ellos.
  await expect(page.getByText(/Los decimales van con punto/)).toBeVisible()
  await expect(page.getByRole('combobox', { name: 'Cómo se escriben los decimales' })).toBeHidden()
  // Nada elegido de entrada sobre las devoluciones (D38).
  await expect(page.getByRole('list', { name: 'Falta para probarlo' }))
    .toContainText('Elige cómo indica el archivo las devoluciones.')
})

test('lo prueba con el archivo antes de guardarlo', async () => {
  await page.getByRole('textbox', { name: /Un nombre/ }).fill('Tienda online (ejemplo)')
  await page.getByRole('combobox', { name: 'Estado «Paid»' }).selectOption('completed')
  await page.getByRole('combobox', { name: 'Estado «Pending»' }).selectOption('pending')
  await page.getByRole('combobox', { name: 'Estado «Cancelled»' }).selectOption('cancelled')
  await page.getByRole('radio', { name: 'Con la cantidad o el importe en negativo' }).check()
  await page.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }).check()
  await expect(page.getByRole('button', { name: 'Guardar y seguir' })).toBeDisabled()

  await page.getByRole('button', { name: 'Probar con el archivo' }).click()

  const tried = page.getByRole('region', { name: 'Prueba con el archivo' })
  await expect(tried).toContainText('De las primeras 7 filas: 6 importadas, 1 con errores, 1 con advertencias.')
  for (const count of ['Ventas: 3', 'Devoluciones: 1', 'Anulaciones: 1', 'Otras: 1']) {
    await expect(tried).toContainText(count)
  }
  await expect(tried.getByRole('row', { name: /O-1003/ })).toContainText('Devoluciones')
  await expect(tried).toContainText('Fila 8 · Fecha: «2025-02-30 10:00» no es una fecha reconocible.')
})

test('lo guarda e importa el archivo con él', async () => {
  await page.getByRole('button', { name: 'Guardar y seguir' }).click()
  await expect(page.getByRole('heading', { name: 'Lo reconocemos: «Tienda online (ejemplo)»' })).toBeVisible()
  await page.getByRole('button', { name: 'Importar estas ventas' }).click()

  await expect(page.getByText('Pendiente de revisar', { exact: true })).toBeVisible({ timeout: 30_000 })
  await page.getByText('Cómo se ha leído el archivo').click()
  await expect(page.getByRole('table', { name: 'Filas del archivo' }).getByRole('row')).toHaveText([
    'Leídas7', 'Importadas6', 'Con advertencias (importadas)1', 'Con errores (no importadas)1',
    'Descartadas: vacías0', 'Descartadas: copias con el mismo identificador de línea0',
  ])
})

test('al confirmarla, el panel cuenta las ventas pero no el pedido pendiente', async () => {
  await page.getByRole('button', { name: 'Confirmar la carga' }).click()
  await expect(page.getByText('Carga confirmada: sus líneas ya cuentan en los análisis.')).toBeVisible()

  await goTo('Hoy')
  const eur = page.getByRole('region', { name: 'Ventas en EUR' })
  const kpi = (name: string, value: string) =>
    expect(eur.getByRole('group', { name }).getByText(value, { exact: true })).toBeVisible()
  await kpi('Ventas netas', '38,50\u00a0€')
  await kpi('Pedidos', '3')
  await kpi('Unidades vendidas', '4')
  await kpi('Importe medio por pedido', '12,83\u00a0€')
})

test('«Productos» compara productos y categorías (D54, D55)', async () => {
  await goTo('Productos')
  await page.getByRole('checkbox', { name: 'Comparar Mug' }).check()
  await page.getByRole('checkbox', { name: 'Comparar T-shirt' }).check()
  const compared = page.getByRole('table', { name: 'Productos comparados en EUR' })
  await expect(compared.getByRole('row', { name: /Mug/ })).toContainText(/8,50.*22,1/)
  await expect(compared.getByRole('row', { name: /T-shirt/ })).toContainText(/20,00.*51,9/)
  await expect(page.locator('.series-line .recharts-curve')).toHaveCount(2)

  // En el móvil, las tablas se desplazan dentro de su recuadro, no la página entera.
  await page.setViewportSize({ width: 390, height: 844 })
  await expect.poll(() => page.evaluate<number>('document.documentElement.scrollWidth')).toBeLessThanOrEqual(390)
  await page.setViewportSize({ width: 1280, height: 720 })

  await page.getByRole('button', { name: 'Categorías' }).click()
  // «home» y «Home» van juntas.
  const rows = page.getByRole('table', { name: /Categorías en EUR/ }).locator('tbody tr')
  await expect(rows).toHaveText([/Clothing.*20,00.*51,9/, /Sin categoría.*10,00.*26,0/, /Home.*8,50.*22,1/])
  await page.getByRole('checkbox', { name: 'Comparar Clothing' }).check()
  await page.getByRole('checkbox', { name: 'Comparar Home' }).check()
  await expect(page.getByRole('heading', { name: 'Comparación de las ventas netas' })).toBeVisible()
})

test('«Países» reparte también por región, dentro de su país (D56)', async () => {
  await goTo('Países')
  await page.getByRole('button', { name: 'Regiones' }).click()
  const rows = page.getByRole('table', { name: /Regiones con ventas en EUR/ }).locator('tbody tr')
  await expect(rows).toHaveText([
    /^Paris\s*Francia\s*15,00/, /^Sin región\s*Portugal\s*15,00/, /^Madrid\s*España\s*8,50/])
  await page.getByRole('button', { name: 'Ver la evolución de Madrid (España)' }).click()
  await expect(page.getByRole('heading', { name: 'Evolución de las ventas netas: Madrid (España)' })).toBeVisible()
})

test('al revertirla, el panel vuelve a estar vacío', async () => {
  await goTo('Cargas')
  await page.getByRole('link', { name: 'tienda_online_cases.csv' }).click()
  await page.getByRole('button', { name: 'Revertir la carga' }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Revertir la carga' }).click()
  await expect(page.getByText('Carga revertida: sus líneas ya no cuentan en los análisis.')).toBeVisible()

  await goTo('Hoy')
  await expect(page.getByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeVisible()
})

test('el perfil ya usado se archiva, deja de ofrecerse al importar y se recupera (D63)', async () => {
  await goTo('Ajustes')
  const name = 'Tienda online (ejemplo)'
  await page.getByRole('button', { name: `Archivar el perfil ${name}` }).click()
  await expect(page.getByRole('listitem', { name })).toContainText('Archivado')

  await goTo('Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(SHOP_FILE)
  await expect(page.getByRole('heading', { name: '¿De qué programa viene?' })).toBeVisible()
  await expect(page.getByText(name)).toHaveCount(0)

  await goTo('Ajustes')
  await page.getByRole('button', { name: `Recuperar el perfil ${name}` }).click()
  await expect(page.getByRole('button', { name: `Archivar el perfil ${name}` })).toBeVisible()
})

test('las opciones avanzadas clasifican por referencia y por prefijo de pedido (D64)', async () => {
  await goTo('Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(SHOP_FILE)
  // El perfil recuperado ya lo reconoce: para crear otro hay que decirlo.
  await page.getByText('¿Es otra cosa?').click()
  await page.getByRole('radio', { name: /De otro programa/ }).check()
  await page.getByRole('button', { name: 'Decir qué es cada columna' }).click()
  await page.getByRole('textbox', { name: /Un nombre/ }).fill('Con envíos (ejemplo)')
  await page.getByRole('combobox', { name: 'Estado «Paid»' }).selectOption('completed')
  await page.getByRole('combobox', { name: 'Estado «Pending»' }).selectOption('pending')
  await page.getByRole('combobox', { name: 'Estado «Cancelled»' }).selectOption('cancelled')
  await page.getByRole('radio', { name: 'Con la cantidad o el importe en negativo' }).check()
  await page.getByText(/^Opciones avanzadas/).click()
  // C3 pasa a ser un envío: O-1004, pagado, lo es; O-1006, anulado, sigue anulado.
  await page.getByRole('textbox', { name: 'Envíos' }).fill('c*')
  await page.getByRole('button', { name: 'Probar con el archivo' }).click()

  const tried = page.getByRole('region', { name: 'Prueba con el archivo' })
  for (const count of ['Ventas: 2', 'Envíos: 1', 'Anulaciones: 1', 'Devoluciones: 1', 'Otras: 1']) {
    await expect(tried).toContainText(count)
  }
})
