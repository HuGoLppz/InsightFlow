/**
 * Coste, tienda, canal, vendedor y hora: margen (D79), filtro de tienda (D80), horarios (D81),
 * pedido (D87), objetivo (D89), informe (D90), cuadre (D91) y descarga de todo (D96).
 *
 * El archivo es backend/sample-data/examples/tienda_costes_cases.csv con una hora añadida a
 * cada línea (el original solo trae la fecha); las cuentas de dinero son las de los tests del
 * backend (test_origins.py y test_cost.py):
 *
 *   Factura  Día (marzo 2026)  Importe        Coste           Tienda
 *   F-1      lun 2, 10:15      100 y 15       10 × 4 = 40; —  Centro
 *   F-2      mar 3, 11:30      −10 (devuelta) −4              Centro
 *   F-3      mié 4, 17:00      18 y −5 (vale) «consultar»; —  Norte
 *   F-4      jue 5, 12:00      0 (regalo)     2,50            sin tienda
 *   F-5      vie 6, 18:45      −10 (devuelta) −4              Centro
 *
 * Ventas netas: 100 + 15 − 10 + 18 − 5 + 0 − 10 = 108. Con coste, el vale incluido (un descuento
 * cuesta 0, D79): 100 − 10 − 5 + 0 − 10 = 75 (75 / 108 = 69,4 %, hacia abajo).
 * Coste 40 − 4 + 0 + 2,50 − 4 = 34,50; margen 40,50 (54,0 %).
 * Centro: 95 de ventas; con coste 80 (84,2 %), coste 32, margen 48 (60,0 %). Norte: 13, y de ellas
 * solo el vale tiene coste: sin margen.
 * Pedidos con alguna venta: F-1, F-3 y F-4. Unidades: 10 + 1 − 1 + 3 + 1 − 1 = 13.
 */

import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { inflateRawSync } from 'node:zlib'
import { carla, filterBy, logInToCompany, openScreen } from './helpers.ts'

test.describe.configure({ mode: 'serial' })

const backend = path.resolve(import.meta.dirname, '..', '..', 'backend')
const TIMES: Record<string, string> = {
  '02/03/2026': '10:15', '03/03/2026': '11:30', '04/03/2026': '17:00',
  '05/03/2026': '12:00', '06/03/2026': '18:45',
}
const FILE_NAME = 'tienda_costes_horas.csv'
const csv = Buffer.from(readFileSync(path.join(backend, 'sample-data', 'examples', 'tienda_costes_cases.csv'), 'utf-8')
  .replace(/\d\d\/\d\d\/2026/g, (day) => `${day} ${TIMES[day]}`))
const profile = {
  ...JSON.parse(readFileSync(path.join(backend, 'tests', 'fixtures', 'tienda_costes_profile.json'), 'utf-8')),
  date_format: '%d/%m/%Y %H:%M',
}

let page: Page

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  await logInToCompany(page, carla)
  // El perfil se crea por la API: el asistente ya se prueba en wizard.spec.ts.
  const created = await page.request.post(`/api/companies/${carla.company.id}/profiles`, { data: profile })
  expect(created.status()).toBe(201)
})

test.afterAll(async () => {
  await page.close()
})

const goTo = (screen: string) => openScreen(page, screen)

const sales = () => page.getByRole('region', { name: 'Ventas en EUR' })
const netSales = () => sales().getByRole('group', { name: 'Ventas netas' })

test('importa el archivo con coste, tienda y hora, y lo confirma', async () => {
  await goTo('Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles({ name: FILE_NAME, mimeType: 'text/csv', buffer: csv })
  await page.getByRole('radio', { name: profile.name }).check()
  await page.getByRole('button', { name: 'Importar con este perfil' }).click()

  await expect(page.getByText('Pendiente de revisar', { exact: true })).toBeVisible({ timeout: 30_000 })
  await page.getByRole('button', { name: 'Confirmar la carga' }).click()
  await expect(page.getByText('Carga confirmada: sus líneas ya cuentan en los análisis.')).toBeVisible()
})

test('el filtro de tienda cambia las ventas, y el margen sale con su cobertura (D79, D80)', async () => {
  await goTo('Hoy')
  const margin = sales().getByRole('group', { name: 'Margen en EUR' })
  await expect(netSales()).toContainText('108,00')
  await expect(margin).toContainText(/54,0\s%.*40,50\s€, con un coste de 34,50\s€/)
  await expect(margin).toContainText(/El 69,4\s% de las ventas tiene coste/)

  await filterBy(page, 'Tienda', 'Centro')
  await expect(netSales()).toContainText('95,00')
  await expect(margin).toContainText(/60,0\s%.*48,00\s€, con un coste de 32,00\s€/)
  await expect(margin).toContainText(/El 84,2\s% de las ventas tiene coste/)

  await filterBy(page, 'Tienda', 'Norte')
  await expect(netSales()).toContainText('13,00')
  await expect(margin).toContainText('No disponible')

  await page.getByRole('button', { name: 'Quitar el filtro «Tienda: Norte»' }).click()
  await expect(netSales()).toContainText('108,00')
})

test('«Horarios» reparte las ventas por día y por hora (D81)', async () => {
  await goTo('Horarios')
  const days = page.getByRole('table', { name: 'Ventas y pedidos por día de la semana, en EUR' })
  // Del lunes 2 al viernes 6 hay un día de cada uno: la media es el total.
  await expect(days.getByRole('row', { name: /^Lunes/ })).toHaveText(/^Lunes\s*1\s*115,00\s*115,00\s*1\s*1$/)
  await expect(days.getByRole('row', { name: /^Miércoles/ })).toHaveText(/^Miércoles\s*1\s*13,00\s*13,00\s*1\s*1$/)

  const hours = page.getByRole('table', { name: 'Ventas netas de media por día y hora, en EUR' })
  // La fila de las 10: solo el lunes vendió (115); la de las 17, solo el miércoles (18 − 5).
  await expect(hours.getByRole('row', { name: /^10 h/ }).getByRole('cell').first()).toHaveText('115')
  await expect(hours.getByRole('row', { name: /^17 h/ }).getByRole('cell').nth(2)).toHaveText('13')
  await expect(page.getByRole('list', { name: 'Cuándo se vende más' }).getByRole('listitem').first())
    .toHaveText(/Lunes, de 10:00 a 11:00\s*115,00\sEUR de media/)
})

test('se busca un pedido por su número y se abre su página (D87)', async () => {
  await page.getByRole('combobox', { name: 'Buscar clientes, productos, pedidos y pantallas' }).fill('F-1')
  await page.getByRole('option', { name: 'F-1' }).click()

  await expect(page.getByRole('heading', { name: 'Pedido F-1' })).toBeVisible()
  await expect(page.getByRole('heading', { name: `En ${FILE_NAME}` })).toBeVisible()
  await expect(page.getByRole('table', { name: 'Líneas del pedido' }).locator('tbody tr'))
    .toHaveText([/^Taza\s*A1\s*Ventas?.*2026\s*10\s*—\s*100,00$/, /^Lámina\s*B2.*2026\s*1\s*—\s*15,00$/])
  await expect(page.locator('.order-totals')).toHaveText(/Ventas netas\s*115,00\sEUR/)
})

test('el objetivo del mes se ve en «Hoy», con su ritmo (D89, D127)', async () => {
  await goTo('Ajustes')
  const card = page.getByRole('region', { name: 'Objetivos de ventas' })
  await card.getByLabel('Marzo', { exact: true }).fill('200')
  await card.getByRole('button', { name: 'Guardar los objetivos' }).click()
  await expect(card.getByText('Objetivos guardados.')).toBeVisible()

  await goTo('Hoy')
  // 108 de 200: el 54 %, y faltan 92.
  const target = page.getByRole('region', { name: 'Objetivo de marzo de 2026' })
  await expect(target).toContainText(/108,00\sEUR de 200,00\sEUR/)
  await expect(target).toContainText(/Llevas el 54,0\s%\s*200\s€/)
  // Sin ventas del año anterior, se reparte por días.
  await expect(target).toContainText(/\d+\s€ por (delante|detrás) del objetivo/)
  await expect(target).toContainText('se reparte por igual entre los días')
})

test('el informe del mes trae sus cifras y su objetivo (D90)', async () => {
  await goTo('Informe del mes')
  await expect(page.getByRole('heading', { name: 'Informe de marzo de 2026' })).toBeVisible()
  const figures = page.getByRole('table', { name: 'Cifras del mes en EUR' })
  const row = (name: string) => figures.getByRole('row', { name: new RegExp(`^${name}`) }).getByRole('cell').first()
  await expect(row('Ventas netas')).toHaveText(/^108,00\sEUR$/)
  await expect(row('Pedidos')).toHaveText('3')
  await expect(row('Unidades')).toHaveText('13')
  await expect(row('Importe medio por pedido')).toHaveText(/^36,00\sEUR$/)
  await expect(page.locator('.report-goal'))
    .toHaveText(/200,00\sEUR\. Se ha llegado al 54,0\s% del objetivo; faltan 92,00\sEUR/)
})

test('«Cuadrar» dice si el total coincide o cuánto queda sin explicar (D91)', async () => {
  await page.goto(`/empresas/${carla.company.id}/datos/cuadrar`)
  await page.getByLabel('Desde').fill('2026-03-01')
  await page.getByLabel('Hasta').fill('2026-03-31')
  // El archivo no lleva impuestos: el total del programa, tampoco.
  await page.getByRole('checkbox', { name: 'Lleva los impuestos (IVA)' }).uncheck()
  const total = page.getByLabel('Total que da tu programa')
  const compare = page.getByRole('button', { name: 'Comparar' })

  await total.fill('108,00')
  await compare.click()
  await expect(page.getByText('Cuadra: no queda nada sin explicar.')).toBeVisible()

  await total.fill('120,00')
  await compare.click()
  await expect(page.getByText('Tu programa dice más de lo que se puede explicar.')).toBeVisible()
  await expect(page.locator('.reconciliation-sum > div', { hasText: 'Sin explicar' })).toContainText(/12,00\sEUR/)
})

/** Los archivos de un ZIP, leídos de su índice del final. */
function unzip(zip: Buffer): Map<string, Buffer> {
  const files = new Map<string, Buffer>()
  const index = Buffer.from([0x50, 0x4b, 0x01, 0x02])
  for (let at = zip.indexOf(index); at >= 0; at = zip.indexOf(index, at + 4)) {
    const method = zip.readUInt16LE(at + 10)
    const size = zip.readUInt32LE(at + 20)
    const name = zip.toString('utf-8', at + 46, at + 46 + zip.readUInt16LE(at + 28))
    const header = zip.readUInt32LE(at + 42)
    const start = header + 30 + zip.readUInt16LE(header + 26) + zip.readUInt16LE(header + 28)
    const data = zip.subarray(start, start + size)
    files.set(name, method === 0 ? data : inflateRawSync(data))
  }
  return files
}

test('descarga todos los datos en un ZIP con sus archivos (D96)', async () => {
  await goTo('Ajustes')
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    page.getByRole('link', { name: 'Descargar el ZIP' }).click(),
  ])
  expect(download.suggestedFilename()).toMatch(/\.zip$/)

  const files = unzip(readFileSync(await download.path()))
  // Sin lo que cambia en cada ejecución: la fecha y el identificador del nombre.
  expect([...files.keys()].map((name) => name.replace(/(originales\/|_).*/, '$1')).sort())
    .toEqual(['LEEME.txt', 'cargas.csv', 'originales/', 'perfiles/Tienda con costes_', 'ventas.csv'])
  const original = [...files].find(([name]) => name.startsWith('originales/'))![1]
  expect(original.equals(csv)).toBe(true)
  // La cabecera y las 7 líneas del archivo.
  expect(files.get('ventas.csv')!.toString('utf-8').trim().split('\r\n')).toHaveLength(8)
})
