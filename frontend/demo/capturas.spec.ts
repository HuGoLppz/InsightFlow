/**
 * Recorrido de la demostración: importa Online Retail y guarda las capturas del
 * README en docs/screenshots/ y las imágenes de la página de presentación (portada.ts).
 * Ver demo.config.ts.
 */

import { expect, test, type Page } from '@playwright/test'
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { choosePeriod, openAccount, openScreen, todayIsOpen } from '../e2e/helpers.ts'
import { captureLanding } from './portada.ts'

const seed = JSON.parse(readFileSync(path.join(import.meta.dirname, 'seed.json'), 'utf-8'))
const [user] = seed.users
const ONLINE_RETAIL = path.resolve(
  import.meta.dirname, '..', '..', 'backend', 'sample-data', 'raw', 'Online Retail.xlsx')
// Tienda online ficticia: su perfil se crea con el asistente para la captura.
const SHOP = path.resolve(
  import.meta.dirname, '..', '..', 'backend', 'sample-data', 'examples', 'tienda_online_cases.csv')
const OUT = path.resolve(import.meta.dirname, '..', '..', 'docs', 'screenshots')

/** Toda la página, o solo hasta `maxHeight` píxeles si es muy larga. */
async function capture(page: Page, name: string, maxHeight?: number) {
  await page.waitForLoadState('networkidle')
  await expect(page.getByText(/^Cargando/)).toHaveCount(0)
  // Un margen para que el gráfico se ajuste al ancho nuevo.
  await page.waitForTimeout(2_000)
  const width = page.viewportSize()?.width ?? 1280
  const height = await page.evaluate<number>('document.documentElement.scrollHeight')
  await page.screenshot({
    path: path.join(OUT, `${name}.png`),
    fullPage: true,
    clip: maxHeight ? { x: 0, y: 0, width, height: Math.min(height, maxHeight) } : undefined,
  })
}

test('capturas de la demostración', async ({ page, browser }) => {
  test.skip(!existsSync(ONLINE_RETAIL),
            'Falta backend/sample-data/raw/Online Retail.xlsx: ver backend/sample-data/README.md')

  await page.goto('/entrar')
  await page.getByLabel('Email').fill(user.email)
  await page.getByLabel('Contraseña').fill(seed.password)
  await capture(page, 'login')
  await page.getByRole('button', { name: 'Entrar' }).click()
  await page.getByRole('link', { name: /Tienda de regalos/ }).click()
  await todayIsOpen(page)

  // El asistente creando un perfil para un archivo de otra estructura, ya probado.
  // No se guarda: solo es la captura.
  await openScreen(page, 'Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(SHOP)
  await page.getByRole('radio', { name: /De otro programa/ }).check()
  await page.getByRole('button', { name: 'Decir qué es cada columna' }).click()
  await page.getByRole('textbox', { name: /Un nombre/ }).fill('Tienda online')
  await page.getByRole('combobox', { name: 'Estado «Paid»' }).selectOption('completed')
  await page.getByRole('combobox', { name: 'Estado «Pending»' }).selectOption('pending')
  await page.getByRole('combobox', { name: 'Estado «Cancelled»' }).selectOption('cancelled')
  await page.getByRole('radio', { name: 'Con la cantidad o el importe en negativo' }).check()
  await page.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }).check()
  await page.getByRole('button', { name: 'Probar con el archivo' }).click()
  await expect(page.getByRole('region', { name: 'Prueba con el archivo' })).toBeVisible()
  await page.evaluate('window.scrollTo(0, 0)')
  await capture(page, 'asistente')

  // Importar Online Retail y revisarlo.
  await openScreen(page, 'Importar')
  await page.getByLabel('Archivo CSV o Excel').setInputFiles(ONLINE_RETAIL)
  await page.getByRole('button', { name: /Continuar con «Online Retail/ }).click()
  await expect(page.getByRole('heading', { name: /Lo reconocemos: «Online Retail/ })).toBeVisible({ timeout: 60_000 })
  await page.getByRole('button', { name: 'Importar estas ventas' }).click()
  await expect(page.getByText('Pendiente de revisar', { exact: true }))
    .toBeVisible({ timeout: 10 * 60_000 })
  await capture(page, 'revision', 1900)   // El resumen y las primeras incidencias.
  await page.getByRole('button', { name: 'Confirmar la carga' }).click()
  await expect(page.getByText('Confirmada', { exact: true }).first()).toBeVisible()

  // El panel, los últimos 12 meses por meses.
  await openScreen(page, 'Hoy')
  await choosePeriod(page, 'Últimos 12 meses')
  await page.getByRole('button', { name: 'Mes', exact: true }).click()
  await expect(page.getByText('Ventas netas', { exact: true }).first()).toBeVisible()
  await capture(page, 'panel')

  // Clientes: los grupos y la lista del mismo periodo.
  await openScreen(page, 'Clientes')
  await choosePeriod(page, 'Últimos 12 meses')
  await expect(page.getByRole('group', { name: 'Grupo' }).first()).toBeVisible({ timeout: 60_000 })
  await expect(page.getByRole('table', { name: /^Clientes en GBP/ }).getByRole('row').nth(1)).toBeVisible()
  await capture(page, 'clientes', 1900)
  await page.getByRole('button', { name: 'Comportamiento', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Clientes nuevos y recurrentes' }).getByRole('img')
    .or(page.getByRole('region', { name: 'Clientes nuevos y recurrentes' }).locator('.recharts-surface'))
    .first()).toBeAttached()
  // La distribución de valor y actividad, que queda más abajo, en su propia captura.
  const distribution = page.getByRole('region', { name: 'Distribución de valor y actividad' })
  await expect(distribution.getByRole('table', { name: /^Valor/ })).toBeVisible()
  await distribution.screenshot({ path: path.join(OUT, 'distribucion.png') })

  // Cuántos vuelven (D77): solo su sección.
  const retention = page.getByRole('region', { name: 'Cuántos clientes vuelven' })
  await expect(retention.getByRole('row').nth(2)).toBeVisible({ timeout: 60_000 })
  await retention.screenshot({ path: path.join(OUT, 'retencion.png') })

  // Los que se están perdiendo (D76): solo su sección.
  await page.getByRole('button', { name: 'A recuperar', exact: true }).click()
  const lapsing = page.getByRole('region', { name: 'Clientes que se están perdiendo' })
  await expect(lapsing.getByRole('row').nth(1)).toBeVisible({ timeout: 60_000 })
  await lapsing.screenshot({ path: path.join(OUT, 'perdidos.png') })

  // La ficha del primer cliente de la lista: el de más ventas netas.
  await page.getByRole('button', { name: 'Lista', exact: true }).click()
  await page.getByRole('table', { name: /^Clientes en GBP/ }).getByRole('link').first().click()
  await expect(page.getByRole('region', { name: 'Cada cuánto compra' }).getByRole('heading')).toBeVisible({ timeout: 60_000 })
  await expect(page.getByRole('table', { name: /Pedidos y devoluciones/ }).getByRole('row').nth(1)).toBeVisible()
  await capture(page, 'cliente', 1900)

  // Países y productos: siguen los últimos 12 meses, que pasan de una pantalla a otra (D125).
  await openScreen(page, 'Países')
  await expect(page.getByRole('heading', { name: /Evolución de las ventas netas: Reino Unido/ })).toBeVisible()
  await capture(page, 'paises', 1900)
  await openScreen(page, 'Productos')
  await page.getByRole('button', { name: 'Productos', exact: true }).click()
  await expect(page.getByRole('table', { name: /Productos en GBP/ }).getByRole('link').first()).toBeVisible()
  await capture(page, 'productos', 1900)
  // Los cinco primeros, comparados: el gráfico y sus totales, sin la lista.
  const rows = page.getByRole('table', { name: /Productos en GBP/ }).getByRole('checkbox')
  for (let i = 0; i < 5; i++) await rows.nth(i).check()
  await expect(page.getByRole('table', { name: 'Productos comparados en GBP' }).getByRole('row')).toHaveCount(6)
  await page.evaluate('window.scrollTo(0, 0)')
  await capture(page, 'comparacion', 1350)

  // Devoluciones y descuentos (D78): hasta los primeros productos de la lista.
  await openScreen(page, 'Devoluciones')
  await expect(page.getByRole('table', { name: /Productos con devoluciones/ }).getByRole('row').nth(9))
    .toBeVisible({ timeout: 60_000 })
  await expect(page.locator('.bar-cancelled path').first()).toBeVisible()
  await capture(page, 'devoluciones', 1500)

  await openScreen(page, 'Cargas')
  await capture(page, 'cargas')

  // Miembros: una invitación recién creada, con su enlace, y pendiente. El email es inventado.
  await openScreen(page, 'Miembros')
  const invite = page.getByRole('form', { name: 'Invitar a una persona' })
  await invite.getByLabel('Email').fill('lucia@tienda-de-regalos.example')
  await invite.getByLabel('Rol').selectOption({ label: 'Analista' })
  await invite.getByRole('button', { name: 'Invitar' }).click()
  await expect(page.getByRole('table', { name: 'Invitaciones pendientes' })).toBeVisible()
  await capture(page, 'miembros')

  // Los otros tamaños y el modo oscuro (T51).
  await openScreen(page, 'Hoy')
  await page.setViewportSize({ width: 768, height: 1024 })
  await expect(page.getByText('Ventas netas', { exact: true }).first()).toBeVisible()
  await capture(page, 'tablet', 1024)
  await page.setViewportSize({ width: 390, height: 844 })
  // Solo lo que se ve: en la página entera, la barra de abajo saldría a media altura.
  await expect(page.getByRole('button', { name: 'Más' })).toBeVisible()
  await page.waitForTimeout(2_000)
  await page.screenshot({ path: path.join(OUT, 'movil.png') })
  await page.setViewportSize({ width: 1280, height: 800 })
  await page.emulateMedia({ colorScheme: 'dark' })
  await capture(page, 'oscuro')

  await captureLanding(browser, page)
  await captureExample(page)
})

/** La empresa de ejemplo (D92): Online Retail no trae coste, tienda ni vendedor. */
async function captureExample(page: Page) {
  await page.emulateMedia({ colorScheme: 'light' })
  await page.setViewportSize({ width: 1280, height: 800 })
  await (await openAccount(page, 'Tienda de regalos')).getByRole('button', { name: 'Cambiar de empresa' }).click()
  await page.getByRole('button', { name: /empresa de ejemplo/i }).click()
  await expect(page.getByRole('group', { name: 'Margen en EUR' })).toBeVisible()
  await capture(page, 'ejemplo', 1350)
  await openScreen(page, 'Tiendas, marcas y pagos')
  await expect(page.getByRole('table', { name: /Ventas por tienda en EUR/ })).toBeVisible()
  await capture(page, 'tiendas')
  await openScreen(page, 'Horarios')
  await expect(page.getByRole('table', { name: /por día y hora/ })).toBeVisible()
  await capture(page, 'horarios', 1900)
  await openScreen(page, 'Informe del mes')
  await expect(page.getByRole('table', { name: /Mejores productos en EUR/ })).toBeVisible()
  await capture(page, 'informe')
}
