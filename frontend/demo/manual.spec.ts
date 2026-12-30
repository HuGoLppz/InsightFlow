/**
 * Capturas del manual de uso, en docs/manuals/fuentes/imagenes/. Ver manual.config.ts.
 *
 * Solo datos inventados: la empresa de ejemplo de la aplicación (D92) y una empresa de
 * demostración a la que se importan dos archivos, también inventados (el segundo se genera
 * aquí, con dos años y pico para la estimación y un último mes flojo para los avisos).
 * Las que llevan números (`mark`) los añaden solo para la captura: el manual los explica.
 * Las claves y los enlaces secretos se tapan antes de capturar.
 */

import { expect, test, type Locator, type Page } from '@playwright/test'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { chooseComparison, choosePeriod, openAccount, openScreen } from '../e2e/helpers.ts'

const here = import.meta.dirname
const seed = JSON.parse(readFileSync(path.join(here, 'seed.json'), 'utf-8'))
const [user] = seed.users
const SHOP = path.resolve(here, '..', '..', 'backend', 'sample-data', 'examples', 'tienda_online_cases.csv')
const OUT = path.resolve(here, '..', '..', 'docs', 'manuals', 'fuentes', 'imagenes')

/** Dos años y pico de ventas inventadas, con las columnas de tienda_online_cases.csv. */
function history(today: Date): string {
  const products = [
    ['A1', 'Taza de cerámica', 'Hogar', '8.50'], ['A9', 'Taza de ceramica', 'Hogar', '8.50'],
    ['B2', 'Camiseta', 'Ropa', '20.00'], ['C3', 'Póster', 'Decoración', '5.00'],
    ['D4', 'Vela aromática', 'Decoración', '12.00'], ['E5', 'Cuaderno', 'Papelería', '6.50'],
  ]
  let state = 7
  const random = (n: number) => { state = (state * 48271) % 2147483647; return state % n }
  const rows = ['Order ID,Date,SKU,Product,Category,Qty,Unit Price,Customer,Country,Region,Currency,Status']
  const lastMonth = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - 1, 1))
  const end = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate() - 1))
  let order = 0
  for (const day = new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth() - 28, 1)); day <= end;
    day.setUTCDate(day.getUTCDate() + 1)) {
    const weak = day >= lastMonth && day < new Date(Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), 1))
    const season = [3, 3, 4, 4, 5, 5, 4, 3, 5, 5, 6, 8][day.getUTCMonth()]
    for (let i = 0; i < (weak ? 2 : season); i++) {
      order += 1
      const [ref, name, category, price] = products[random(products.length)]
      const customer = random(40) === 0 ? 'c-007' : `C-${String(random(220) + 1).padStart(3, '0')}`
      rows.push(`T-${order},${day.toISOString().slice(0, 10)} ${10 + random(9)}:${10 + random(49)},${ref},${name},`
        + `${category},${1 + random(3)},${price},${customer},Spain,Madrid,EUR,Paid`)
    }
  }
  return rows.join('\n') + '\n'
}

/** Que no quede nada cargando y las barras hayan terminado de crecer. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await expect(page.getByText(/^(Cargando|Calculando|Buscando|Comprobando)/)).toHaveCount(0, { timeout: 60_000 })
  await page.waitForTimeout(1_500)
}

/** Claves y enlaces secretos: salen como puntos. Se hace justo antes de cada captura: cambiar el
 * valor no sirve, porque React lo vuelve a escribir. Ningún texto corriente mide tanto sin espacios. */
const hide = (page: Page) => page.evaluate(`
  for (const el of document.querySelectorAll('input[readonly], input')) {
    if (/[A-Za-z0-9_-]{24,}/.test(el.value)) el.style.webkitTextSecurity = 'disc'
  }
  for (const el of document.querySelectorAll('pre code, code')) {
    el.textContent = el.textContent.replace(/[A-Za-z0-9_-]{24,}/g, '••••••••••••••••')
  }`)

/** La página desde arriba, hasta `height` píxeles. */
async function capture(page: Page, name: string, height?: number) {
  await settle(page)
  // La barra lateral es fija: con la página desplazada saldría a media altura.
  await page.evaluate('window.scrollTo(0, 0)')
  const full = await page.evaluate<number>('document.documentElement.scrollHeight')
  const width = page.viewportSize()!.width
  await page.screenshot({
    path: path.join(OUT, `${name}.png`), fullPage: true,
    clip: { x: 0, y: 0, width, height: Math.min(full, height ?? full) },
  })
}

/** Una parte de la página, como mucho `height` píxeles, y desde `from` si no empieza arriba. */
async function part(page: Page, target: Locator, name: string, height?: number, from?: Locator) {
  await settle(page)
  await hide(page)
  await page.evaluate('window.scrollTo(0, 0)')
  const box = (await target.boundingBox())!
  const top = from ? (await from.boundingBox())!.y : box.y
  await page.screenshot({
    path: path.join(OUT, `${name}.png`), fullPage: true,
    clip: {
      x: box.x - 8, y: top - 8, width: box.width + 16,
      height: Math.min(box.y + box.height - top + 16, height ?? Infinity),
    },
  })
}

/** Un número encima de la esquina de un elemento, para explicarlo en el manual. */
async function mark(page: Page, target: Locator, n: number) {
  await page.evaluate('window.scrollTo(0, 0)')
  const box = (await target.boundingBox())!
  const style = `position:absolute;left:${Math.max(4, box.x - 11)}px;top:${Math.max(4, box.y - 11)}px;width:24px;height:24px;`
    + 'border-radius:50%;background:#b42318;color:#fff;font:700 13px/24px Inter,sans-serif;text-align:center;z-index:9999'
  // Como texto: estos archivos se compilan sin los tipos del navegador.
  await page.evaluate(`document.body.insertAdjacentHTML('beforeend', '<div class="manual-mark" style="${style}">${n}</div>')`)
}

const unmark = (page: Page) => page.evaluate("document.querySelectorAll('.manual-mark').forEach((m) => m.remove())")

async function importFile(page: Page, file: string) {
  await openScreen(page, 'Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(file)
}

test('capturas del manual de uso', async ({ page, browser }, testInfo) => {
  mkdirSync(OUT, { recursive: true })

  // Entrar.
  await page.goto('/entrar')
  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel('Contraseña').fill(seed.password)
  await capture(page, 'entrar', 760)
  await page.getByRole('button', { name: 'Entrar' }).click()
  await expect(page.getByRole('link', { name: /Tienda de regalos/ })).toBeVisible()
  await part(page, page.getByRole('main'), 'elegir-empresa')
  await page.getByRole('link', { name: /Tienda de regalos/ }).click()

  // Un perfil nuevo con el asistente.
  await importFile(page, SHOP)
  const programs = page.getByRole('heading', { name: '¿De qué programa viene?' })
  await expect(programs).toBeVisible()
  await part(page, page.getByRole('main'), 'importar', 620, programs)
  await page.getByRole('radio', { name: /De otro programa/ }).check()
  await page.getByRole('button', { name: 'Decir qué es cada columna' }).click()
  await page.getByRole('textbox', { name: /Un nombre/ }).fill('Tienda online')
  await page.getByRole('combobox', { name: 'Estado «Paid»' }).selectOption('completed')
  await page.getByRole('combobox', { name: 'Estado «Pending»' }).selectOption('pending')
  await page.getByRole('combobox', { name: 'Estado «Cancelled»' }).selectOption('cancelled')
  await page.getByRole('radio', { name: 'Con la cantidad o el importe en negativo' }).check()
  await page.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }).check()
  await page.getByRole('button', { name: 'Probar con el archivo' }).click()
  const tried = page.getByRole('region', { name: 'Prueba con el archivo' })
  await expect(tried).toBeVisible()
  // Es muy larga: las columnas por un lado y las reglas por otro.
  const form = page.getByRole('main')
  await part(page, form, 'perfil-columnas', 1010, page.getByRole('heading', { name: '¿Qué es cada columna?' }))
  await part(page, form, 'perfil-reglas', 760, page.getByRole('heading', { name: 'Lo que el archivo no dice' }))
  await part(page, tried, 'perfil-prueba')
  await page.getByRole('button', { name: 'Guardar y seguir' }).click()
  await expect(page.getByRole('heading', { name: 'Lo reconocemos: «Tienda online»' })).toBeVisible()
  await part(page, page.getByRole('main'), 'perfil-encaja')

  // Dos años de ventas inventadas, con el mismo perfil.
  const big = testInfo.outputPath('ventas-inventadas.csv')
  writeFileSync(big, history(new Date()), 'utf-8')
  await openScreen(page, 'Hoy')
  await importFile(page, big)
  await page.getByRole('button', { name: 'Importar estas ventas' }).click()
  await expect(page.getByText('Pendiente de revisar', { exact: true })).toBeVisible({ timeout: 5 * 60_000 })
  await part(page, page.getByRole('main'), 'revision', 920)
  await page.getByRole('button', { name: 'Confirmar la carga' }).click()
  await expect(page.getByText('Confirmada', { exact: true }).first()).toBeVisible()
  await openScreen(page, 'Cargas')
  await part(page, page.getByRole('main'), 'cargas', 260)

  // Estimación (hacen falta 24 meses) y avisos (el último mes es flojo).
  await openScreen(page, 'Hoy')
  const forecast = page.locator('section, article, div.card').filter({ has: page.getByRole('heading', { name: /Estimación de los próximos/ }) }).last()
  await expect(page.getByRole('heading', { name: /Estimación de los próximos/ })).toBeVisible({ timeout: 60_000 })
  await part(page, forecast, 'prevision', 760)
  await expect(async () => {
    await openScreen(page, 'Hoy')
    await openScreen(page, 'Avisos')
    await expect(page.getByRole('list', { name: 'Avisos' })).toBeVisible({ timeout: 3_000 })
  }).toPass({ timeout: 90_000 })
  await part(page, page.getByRole('main'), 'avisos', 700)

  // Clientes que compran menos: hacen falta 15 meses, y la empresa de ejemplo tiene 14.
  await openScreen(page, 'Clientes')
  await page.getByRole('button', { name: 'A recuperar', exact: true }).click()
  await expect(page.getByRole('table', { name: /^Clientes que compran menos en EUR/ })).toBeVisible({ timeout: 60_000 })
  await part(page, page.getByRole('region', { name: 'Clientes que compran menos' }), 'compran-menos', 470)

  // Unir repetidos.
  await openScreen(page, 'Archivos')
  await page.getByRole('button', { name: 'Buscar repetidos' }).click()
  await expect(page.getByRole('heading', { name: 'Se parecen' })).toBeVisible()
  const merges = page.locator('.card, section').filter({ has: page.getByRole('heading', { name: 'Clientes y productos repetidos' }) }).last()
  await part(page, merges, 'repetidos', 760)

  // Miembros y la invitación, vista por quien la recibe. El email es inventado.
  await openScreen(page, 'Miembros')
  const invite = page.getByRole('form', { name: 'Invitar a una persona' })
  await invite.getByLabel('Email').fill('lucia@tienda-de-regalos.example')
  await invite.getByLabel('Rol').selectOption({ label: 'Analista' })
  await invite.getByRole('button', { name: 'Invitar' }).click()
  const link = await page.getByLabel('Enlace de la invitación').inputValue()
  await part(page, page.getByRole('main'), 'miembros')
  const guest = await browser.newContext({
    locale: 'es-ES', timezoneId: 'Europe/Madrid', viewport: { width: 1200, height: 880 }, deviceScaleFactor: 1.5,
  })
  const guestPage = await guest.newPage()
  await guestPage.goto(link)
  await expect(guestPage.getByRole('heading', { name: /Invitación a/ })).toBeVisible()
  await capture(guestPage, 'invitacion', 800)
  await guest.close()

  await captureExample(page)
})

/** La empresa de ejemplo (D92) trae coste, tiendas, marcas, formas de pago, impuestos y existencias. */
async function captureExample(page: Page) {
  await (await openAccount(page, 'Tienda de regalos')).getByRole('button', { name: 'Cambiar de empresa' }).click()
  await page.getByRole('button', { name: /empresa de ejemplo/i }).click()
  const margin = page.getByRole('group', { name: 'Margen en EUR' })
  await expect(margin).toBeVisible()
  await part(page, margin, 'margen')

  // El panel, con números.
  await choosePeriod(page, 'Últimos 3 meses')
  await settle(page)
  await mark(page, page.getByRole('navigation', { name: 'Secciones' }), 1)
  await mark(page, page.locator('.filter-bar'), 2)
  await mark(page, page.getByRole('button', { name: 'Añadir filtro' }), 3)
  await mark(page, page.getByRole('button', { name: /^Frente a/ }), 4)
  await mark(page, page.locator('.kpi-grid').first(), 5)
  await capture(page, 'panel', 1000)
  await unmark(page)
  const why = page.locator('.card, section').filter({ has: page.getByRole('heading', { name: 'Por qué han cambiado las ventas' }) }).last()
  await part(page, why, 'porque', 760)
  await part(page, page.locator('.provenance'), 'procedencia')
  await page.getByRole('combobox', { name: 'Buscar clientes, productos y pedidos' }).fill('café')
  await expect(page.getByRole('listbox', { name: 'Resultados' }).getByRole('option').first()).toBeVisible()
  await page.waitForTimeout(500)
  await page.screenshot({ path: path.join(OUT, 'buscador.png'), clip: { x: 0, y: 0, width: 640, height: 520 } })
  await page.keyboard.press('Escape')

  // Cuadrar con otro programa: un total inventado, para que salga algo sin explicar.
  await openScreen(page, 'Cuadrar con tu programa')
  const now = new Date()
  const first = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 1))
  const last = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 0))
  await page.getByLabel('Desde').fill(first.toISOString().slice(0, 10))
  await page.getByLabel('Hasta').fill(last.toISOString().slice(0, 10))
  await page.getByLabel('Total que da tu programa').fill('12500,00')
  await page.getByRole('button', { name: 'Comparar' }).click()
  await expect(page.locator('.reconciliation-sum')).toBeVisible()
  await part(page, page.getByRole('main'), 'cuadrar', 1150)

  await openScreen(page, 'Productos')
  await page.getByRole('button', { name: 'Productos', exact: true }).click()
  await expect(page.getByRole('table', { name: /Productos en EUR/ }).getByRole('link').first()).toBeVisible()
  await part(page, page.locator('.currency-block').first(), 'productos', 860)
  await part(page, page.getByRole('region', { name: 'Productos que sostienen el negocio' }), 'sostienen', 520)
  await part(page, page.getByRole('region', { name: 'Productos que se compran juntos' }), 'juntos', 470)
  const rows = page.getByRole('table', { name: /Productos en EUR/ }).getByRole('checkbox')
  for (let i = 0; i < 3; i++) await rows.nth(i).check()
  await expect(page.getByRole('table', { name: 'Productos comparados en EUR' }).getByRole('row')).toHaveCount(4)
  await part(page, page.locator('.currency-block').first(), 'comparacion', 840)

  await page.getByRole('button', { name: 'Se paran', exact: true }).click()
  await part(page, page.getByRole('region', { name: 'Productos que se están parando' }), 'parando', 470)
  await page.getByRole('button', { name: 'Productos', exact: true }).click()

  // Cada fila, frente al periodo anterior.
  await page.getByRole('button', { name: 'Quitar la selección' }).click()
  await choosePeriod(page, 'Últimos 3 meses')
  await chooseComparison(page, 'Periodo anterior')
  const compared = page.getByRole('table', { name: /Productos en EUR/ })
  await expect(compared.getByRole('columnheader', { name: 'Antes' })).toBeVisible()
  await settle(page)
  await page.evaluate('window.scrollTo(0, 0)')
  // Hasta «Diferencia»: las columnas del margen no caben y saldrían cortadas.
  const table = (await compared.boundingBox())!
  const lastColumn = (await compared.getByRole('columnheader', { name: 'Diferencia' }).boundingBox())!
  await page.screenshot({
    path: path.join(OUT, 'comparar-filas.png'), fullPage: true,
    clip: { x: table.x, y: table.y, width: lastColumn.x + lastColumn.width - table.x, height: 440 },
  })

  await openScreen(page, 'Existencias')
  await expect(page.getByRole('heading', { name: 'Parados' })).toBeVisible({ timeout: 60_000 })
  await capture(page, 'existencias', 1200)

  await openScreen(page, 'Países')
  await expect(page.getByRole('heading', { name: /Evolución de las ventas netas: España/ })).toBeVisible()
  await part(page, page.locator('.currency-block').first(), 'paises', 800)

  await openScreen(page, 'Devoluciones')
  await expect(page.getByRole('table', { name: /Productos con devoluciones/ }).getByRole('row').nth(2))
    .toBeVisible({ timeout: 60_000 })
  await part(page, page.locator('.currency-block').first(), 'devoluciones', 1130)

  // Clientes, sección a sección.
  await openScreen(page, 'Clientes')
  await choosePeriod(page, 'Últimos 12 meses')
  await expect(page.getByRole('group', { name: 'Grupo' })).toBeVisible({ timeout: 60_000 })
  await part(page, page.locator('.currency-block').first(), 'segmentos', 640)
  await page.getByRole('button', { name: 'Comportamiento', exact: true }).click()
  await part(page, page.getByRole('region', { name: 'Clientes nuevos y recurrentes' }), 'nuevos')
  await part(page, page.getByRole('region', { name: 'De la primera a la segunda compra' }), 'segunda', 900)
  await part(page, page.getByRole('region', { name: 'Cuántos clientes vuelven' }), 'retencion', 640)
  await part(page, page.getByRole('region', { name: 'Cuánto gasta un cliente con el tiempo' }), 'gasto', 560)
  await part(page, page.getByRole('region', { name: 'Distribución de valor y actividad' }), 'distribucion', 560)
  await page.getByRole('button', { name: 'A recuperar', exact: true }).click()
  await part(page, page.getByRole('region', { name: 'Clientes que se están perdiendo' }), 'perdidos', 470)
  await expect(page.getByRole('table', { name: /^Productos que han dejado de pedir en EUR/ })).toBeVisible()
  await part(page, page.getByRole('region', { name: 'Productos que han dejado de pedir' }), 'dejados', 470)
  await page.getByRole('button', { name: 'Lista', exact: true }).click()
  await page.getByRole('table', { name: /^Clientes en EUR/ }).getByRole('link').first().click()
  await expect(page.getByRole('region', { name: 'Cada cuánto compra' }).getByRole('heading')).toBeVisible({ timeout: 60_000 })
  await expect(page.getByRole('table', { name: /Pedidos y devoluciones/ }).getByRole('row').nth(1)).toBeVisible()
  await part(page, page.getByRole('main'), 'ficha', 1130)

  await openScreen(page, 'Tiendas, marcas y pagos')
  await expect(page.getByRole('table', { name: /Ventas por tienda en EUR/ })).toBeVisible()
  await part(page, page.getByRole('main'), 'tiendas', 640, page.getByRole('heading', { name: /^Ventas por tienda/ }))
  await openScreen(page, 'Horarios')
  await expect(page.getByRole('table', { name: /por día y hora/ })).toBeVisible()
  await part(page, page.getByRole('main'), 'horarios', 900, page.getByRole('heading', { name: 'Ventas en EUR' }))

  await openScreen(page, 'Informes a medida')
  await capture(page, 'informes-inicio', 760)
  await page.getByRole('link', { name: /Ventas por tienda y mes/i }).click()
  await expect(page.getByRole('table').first()).toBeVisible({ timeout: 60_000 })
  await capture(page, 'informes', 1100)

  await openScreen(page, 'Impuestos')
  await expect(page.getByRole('table', { name: /Impuestos por tipo/ })).toBeVisible()
  await capture(page, 'impuestos', 1100)

  // Un objetivo para cada mes de los dos años de datos.
  await openScreen(page, 'Objetivos')
  const targets = page.getByRole('region', { name: 'Objetivos de ventas' })
  await expect(targets.getByRole('textbox')).toHaveCount(12)
  for (const month of await targets.getByRole('textbox').all()) await month.fill('9000')
  await targets.getByRole('button', { name: 'Guardar los objetivos' }).click()
  await expect(targets.getByText('Objetivos guardados.')).toBeVisible()
  await part(page, page.getByRole('main'), 'ajustes', 900)
  await openScreen(page, 'Conexiones')
  await page.getByLabel('Nombre de la clave de asistente').fill('Asistente del portátil')
  await page.getByRole('button', { name: 'Crear la clave de asistente' }).click()
  await expect(page.getByLabel('Clave de asistente nueva')).toBeVisible()
  const assistant = page.locator('.card, section').filter({ has: page.getByRole('heading', { name: 'Preguntar desde un asistente de IA' }) }).last()
  await part(page, assistant, 'asistente-ia', 760)
  await openScreen(page, 'Miembros')
  await page.getByRole('button', { name: 'Ver la actividad' }).click()
  const activity = page.locator('.card, section').filter({ has: page.getByRole('heading', { name: 'Registro de actividad' }) }).last()
  await part(page, activity, 'actividad', 620)

  await openScreen(page, 'Hoy')
  await expect(page.getByRole('region', { name: /^Objetivo de/ })).toBeVisible()
  await part(page, page.getByRole('region', { name: /^Objetivo de/ }), 'objetivo')

  await openScreen(page, 'Informe del mes')
  await expect(page.getByRole('table', { name: /Mejores productos en EUR/ })).toBeVisible()
  await part(page, page.getByRole('main'), 'informe', 1350)

  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(page.url().replace(/(empresas\/[^/]+).*/, '$1'))
  await expect(page.getByText('Ventas netas', { exact: true }).first()).toBeVisible()
  await expect(page.getByRole('button', { name: 'Más' })).toBeVisible()
  await settle(page)
  // Solo lo que se ve: en la página entera, la barra de abajo saldría a media altura.
  await page.screenshot({ path: path.join(OUT, 'movil.png') })
}
