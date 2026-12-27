/**
 * Capturas del manual de uso, en docs/manuals/fuentes/imagenes/. Ver manual.config.ts.
 *
 * Las que llevan números (`mark`) los añaden solo para la captura: el manual los explica.
 */

import { expect, test, type Locator, type Page } from '@playwright/test'
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import path from 'node:path'

const here = import.meta.dirname
const seed = JSON.parse(readFileSync(path.join(here, 'seed.json'), 'utf-8'))
const [user] = seed.users
const DATA = path.resolve(here, '..', '..', 'backend', 'sample-data')
const ONLINE_RETAIL = path.join(DATA, 'raw', 'Online Retail.xlsx')
const SHOP = path.join(DATA, 'examples', 'tienda_online_cases.csv')
const OUT = path.resolve(here, '..', '..', 'docs', 'manuals', 'fuentes', 'imagenes')

/** Que no quede nada cargando y las barras hayan terminado de crecer. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await expect(page.getByText(/^(Cargando|Calculando|Buscando|Comprobando)/)).toHaveCount(0, { timeout: 60_000 })
  await page.waitForTimeout(1_500)
}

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

async function goTo(page: Page, section: string) {
  const link = page.getByRole('navigation', { name: 'Secciones' }).getByRole('link', { name: section, exact: true })
  await link.click()
  await expect(link).toHaveAttribute('aria-current', 'page')
}

test('capturas del manual de uso', async ({ page, browser }) => {
  test.skip(!existsSync(ONLINE_RETAIL),
            'Falta backend/sample-data/raw/Online Retail.xlsx: ver backend/sample-data/README.md')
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
  await goTo(page, 'Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(SHOP)
  const programs = page.getByRole('heading', { name: '¿De qué programa viene?' })
  await expect(programs).toBeVisible()
  await part(page, page.getByRole('main'), 'importar', 620, programs)
  await page.getByRole('button', { name: 'Crear un perfil nuevo' }).click()
  await page.getByRole('textbox', { name: 'Nombre del perfil' }).fill('Tienda online')
  await page.getByRole('combobox', { name: 'Estado «Paid»' }).selectOption('completed')
  await page.getByRole('combobox', { name: 'Estado «Pending»' }).selectOption('pending')
  await page.getByRole('combobox', { name: 'Estado «Cancelled»' }).selectOption('cancelled')
  await page.getByRole('radio', { name: 'Con la cantidad o el importe en negativo' }).check()
  await page.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }).check()
  await page.getByRole('button', { name: 'Probar con el archivo' }).click()
  const tried = page.getByRole('region', { name: 'Prueba con el archivo' })
  await expect(tried).toBeVisible()
  // Es muy larga: las columnas por un lado y las reglas por otro.
  const form = page.getByRole('heading', { name: 'Crear un perfil nuevo' }).locator('xpath=ancestor::*[contains(@class, "card")][1]')
  await part(page, form, 'perfil-columnas', 1010)
  await part(page, form, 'perfil-reglas', 760, page.getByText('Fechas, números y moneda', { exact: true }))
  await part(page, tried, 'perfil-prueba')
  await page.getByRole('button', { name: 'Guardar el perfil' }).click()
  await expect(page.getByRole('radio', { name: 'Tienda online' })).toBeChecked()
  await part(page, page.getByRole('main'), 'perfil-encaja')

  // Online Retail, con su plantilla.
  await goTo(page, 'Panel general')
  await goTo(page, 'Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(ONLINE_RETAIL)
  await page.getByRole('button', { name: /Crear el perfil «Online Retail/ }).click()
  await expect(page.getByRole('radio', { name: /Online Retail/ })).toBeChecked({ timeout: 60_000 })
  await page.getByRole('button', { name: 'Importar con este perfil' }).click()
  await expect(page.getByText('Pendiente de revisar', { exact: true })).toBeVisible({ timeout: 10 * 60_000 })
  await part(page, page.getByRole('main'), 'revision', 920)
  await page.getByRole('button', { name: 'Confirmar la carga' }).click()
  await expect(page.getByText('Confirmada', { exact: true }).first()).toBeVisible()
  await goTo(page, 'Cargas')
  await part(page, page.getByRole('main'), 'cargas', 210)

  // El panel, con números.
  await goTo(page, 'Panel general')
  await page.getByRole('button', { name: 'Últimos 3 meses' }).click()
  await settle(page)
  await mark(page, page.getByRole('complementary'), 1)
  await mark(page, page.locator('.filter-bar'), 2)
  await mark(page, page.getByLabel('País', { exact: true }), 3)
  await mark(page, page.getByText('Comparar con', { exact: true }), 4)
  await mark(page, page.locator('.kpi-grid').first(), 5)
  await mark(page, page.locator('.chart-card').first(), 6)
  await capture(page, 'panel', 1250)
  await unmark(page)
  await part(page, page.locator('.provenance'), 'procedencia')
  await page.getByRole('combobox', { name: 'Buscar clientes, productos y pedidos' }).fill('white')
  await expect(page.getByRole('listbox', { name: 'Resultados' }).getByRole('option').first()).toBeVisible()
  await page.waitForTimeout(500)
  await page.screenshot({ path: path.join(OUT, 'buscador.png'), clip: { x: 0, y: 0, width: 640, height: 520 } })
  await page.keyboard.press('Escape')

  // Cuadrar con otro programa: un total inventado, para que salga algo sin explicar.
  await page.getByRole('link', { name: /cuadra/i }).click()
  await page.getByLabel('Desde').fill('2011-11-01')
  await page.getByLabel('Hasta').fill('2011-11-30')
  await page.getByLabel('Total que da tu programa').fill('1500000,00')
  await page.getByRole('button', { name: 'Comparar' }).click()
  await expect(page.locator('.reconciliation-sum')).toBeVisible()
  await part(page, page.getByRole('main'), 'cuadrar', 1150)

  await goTo(page, 'Productos')
  await expect(page.getByRole('button', { name: /Ver la evolución de/ }).first()).toBeVisible()
  await part(page, page.locator('.currency-block').first(), 'productos', 860, page.locator('.chart-card').first())
  await part(page, page.getByRole('region', { name: 'Productos que sostienen el negocio' }), 'sostienen', 520)
  await part(page, page.getByRole('region', { name: 'Productos que se están parando' }), 'parando', 470)
  await part(page, page.getByRole('region', { name: 'Productos que se compran juntos' }), 'juntos', 470)
  const rows = page.getByRole('table', { name: /Productos en GBP/ }).getByRole('checkbox')
  for (let i = 0; i < 3; i++) await rows.nth(i).check()
  await expect(page.getByRole('table', { name: 'Productos comparados en GBP' }).getByRole('row')).toHaveCount(4)
  await part(page, page.locator('.currency-block').first(), 'comparacion', 840, page.locator('.chart-card').first())

  await goTo(page, 'Países')
  await expect(page.getByRole('heading', { name: /Evolución de las ventas netas: Reino Unido/ })).toBeVisible()
  await part(page, page.locator('.currency-block').first(), 'paises', 800)

  await goTo(page, 'Devoluciones')
  await expect(page.getByRole('table', { name: /Productos con devoluciones/ }).getByRole('row').nth(5))
    .toBeVisible({ timeout: 60_000 })
  await expect(page.locator('.bar-cancelled path').first()).toBeVisible()
  await part(page, page.locator('.currency-block').first(), 'devoluciones', 1130)

  // Clientes, sección a sección.
  await goTo(page, 'Clientes')
  await expect(page.getByRole('heading', { name: 'Segmentos', exact: true })).toBeVisible({ timeout: 60_000 })
  await part(page, page.getByRole('region', { name: 'Clientes nuevos y recurrentes' }), 'nuevos')
  await part(page, page.getByRole('region', { name: 'Segmentos', exact: true }), 'segmentos')
  await part(page, page.getByRole('region', { name: 'Cuántos clientes vuelven' }), 'retencion', 640)
  await part(page, page.getByRole('region', { name: 'Cuánto gasta un cliente con el tiempo' }), 'gasto', 560)
  await part(page, page.getByRole('region', { name: 'Distribución de valor y actividad' }), 'distribucion', 560)
  await part(page, page.getByRole('region', { name: 'Clientes que se están perdiendo' }), 'perdidos', 470)
  await page.getByRole('table', { name: /^Clientes en GBP/ }).getByRole('link').first().click()
  await expect(page.getByRole('heading', { name: /^Segmento \d/ })).toBeVisible({ timeout: 60_000 })
  await expect(page.getByRole('table', { name: /Pedidos y devoluciones/ }).getByRole('row').nth(1)).toBeVisible()
  await part(page, page.getByRole('main'), 'ficha', 1130)

  // Miembros y la invitación, vista por quien la recibe. El email es inventado.
  await goTo(page, 'Miembros')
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

  await goTo(page, 'Ajustes')
  await expect(page.getByRole('listitem', { name: 'Tienda online' })).toBeVisible()
  await part(page, page.getByRole('main'), 'ajustes')

  await page.setViewportSize({ width: 390, height: 844 })
  await goTo(page, 'Panel general')
  await expect(page.getByText('Ventas netas', { exact: true }).first()).toBeVisible()
  await expect(page.getByRole('button', { name: 'Más' })).toBeVisible()
  await settle(page)
  // Solo lo que se ve: en la página entera, la barra de abajo saldría a media altura.
  await page.screenshot({ path: path.join(OUT, 'movil.png') })
  await page.setViewportSize({ width: 1200, height: 880 })
  await captureExample(page)
})

/** La empresa de ejemplo (D92): Online Retail no trae coste, tienda ni vendedor. */
async function captureExample(page: Page) {
  await page.getByRole('button', { name: 'Cambiar de empresa' }).or(page.getByRole('link', { name: 'Cambiar de empresa' })).click()
  await page.getByRole('button', { name: /empresa de ejemplo/i }).click()
  const margin = page.getByRole('group', { name: 'Margen en EUR' })
  await expect(margin).toBeVisible()
  await part(page, margin, 'margen')

  await goTo(page, 'Tiendas, marcas y pagos')
  await expect(page.getByRole('table', { name: /Ventas por tienda en EUR/ })).toBeVisible()
  await part(page, page.getByRole('main'), 'tiendas', 640, page.getByRole('heading', { name: /^Ventas por tienda/ }))
  await goTo(page, 'Horarios')
  await expect(page.getByRole('table', { name: /por día y hora/ })).toBeVisible()
  await part(page, page.getByRole('main'), 'horarios', 900, page.getByRole('heading', { name: 'Ventas en EUR' }))

  // Un objetivo para cada mes del año de los datos: el panel enseña el del último mes con ventas.
  await goTo(page, 'Ajustes')
  const targets = page.getByRole('region', { name: 'Objetivos de ventas' })
  await expect(targets.getByRole('textbox')).toHaveCount(12)
  for (const month of await targets.getByRole('textbox').all()) await month.fill('9000')
  await targets.getByRole('button', { name: 'Guardar los objetivos' }).click()
  await expect(targets.getByText('Objetivos guardados.')).toBeVisible()
  await goTo(page, 'Panel general')
  await expect(page.getByRole('region', { name: /^Objetivo de/ })).toBeVisible()
  await part(page, page.getByRole('region', { name: /^Objetivo de/ }), 'objetivo')

  await goTo(page, 'Informe del mes')
  await expect(page.getByRole('table', { name: /Mejores productos en EUR/ })).toBeVisible()
  await part(page, page.getByRole('main'), 'informe', 1350)
}
