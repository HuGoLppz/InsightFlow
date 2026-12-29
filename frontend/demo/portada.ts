/**
 * Las imágenes de la página de presentación (T53), en src/landing/images/: la aplicación de
 * verdad, con Online Retail, en claro y en oscuro, para pantalla ancha y para el móvil.
 *
 * Las hace `npm run demo:capturas` al final de su recorrido. Cada imagen de la página es un
 * nombre de `SHOTS`; para añadir otra, se añade aquí y se usa en src/landing/content.ts.
 */

import { expect, type Browser, type Locator, type Page } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const OUT = path.resolve(import.meta.dirname, '..', 'src', 'landing', 'images')

const SCHEMES = ['light', 'dark'] as const
const SIZES = {
  // Con este ancho, el contenido mide 860 px: lo justo para que las tablas sigan siendo tablas.
  wide: { width: 1196, height: 1000 },
  phone: { width: 390, height: 844 },
}
/** El panel, con más sitio para que los filtros quepan en menos líneas. */
const PANEL = { wide: { width: 1320, height: 860 }, phone: { width: 390, height: 760 } }
type Size = keyof typeof SIZES

type Shot = {
  name: string
  /** Abre la pantalla y devuelve lo primero que sale en la imagen, que va de borde a borde. */
  open: (page: Page, size: Size) => Promise<Locator>
}

/** El alto de las imágenes de los análisis: iguales, para que la página no salte al cambiar. */
const HEIGHT: Record<Size, number> = { wide: 492, phone: 520 }

const SHOTS: Shot[] = [
  {
    name: 'productos',
    open: async (page) => {
      await page.goto(`${company(page)}/productos?periodo=last12m`)
      const rows = page.getByRole('table', { name: /Productos en GBP/ }).getByRole('checkbox')
      for (const i of [0, 1, 2]) await rows.nth(i).check()
      await expect(page.getByRole('table', { name: 'Productos comparados en GBP' }).getByRole('row')).toHaveCount(4)
      return page.locator('.card').filter({ has: page.locator('.recharts-surface') }).first()
    },
  },
  {
    name: 'perdidos',
    open: async (page) => {
      await page.goto(`${company(page)}/clientes?periodo=last12m&ver=recuperar`)
      return page.getByRole('region', { name: 'Clientes que se están perdiendo' }).locator('.table-wrap').first()
    },
  },
  {
    name: 'retencion',
    open: async (page) => {
      await page.goto(`${company(page)}/clientes?periodo=last12m&ver=comportamiento`)
      return page.getByRole('region', { name: 'Cuántos clientes vuelven' }).locator('.table-wrap').first()
    },
  },
  {
    name: 'devoluciones',
    open: async (page) => {
      await page.goto(`${company(page)}/ventas/devoluciones?periodo=last12m`)
      await expect(page.locator('.bar-cancelled path').first()).toBeVisible()
      return page.locator('.card').filter({ has: page.locator('.recharts-surface') }).first()
    },
  },
  {
    name: 'paises',
    open: async (page) => {
      await page.goto(`${company(page)}/ventas/paises?periodo=last12m`)
      return page.locator('.table-wrap').filter({ has: page.getByRole('table', { name: /^Países con ventas/ }) })
    },
  },
]

/** El panel de los últimos 3 meses por semanas, con la pantalla entera: la imagen de arriba. */
async function openPanel(page: Page) {
  await page.goto(`${company(page)}?periodo=last3m`)
  await page.getByRole('button', { name: 'Semana', exact: true }).click()
  await expect(page.locator('.recharts-surface').first()).toBeVisible()
  await page.evaluate('window.scrollTo(0, 0)')
}

/** «/empresas/<id>» de la empresa que está abierta en la página. */
const company = (page: Page) => /\/empresas\/[^/?#]+/.exec(page.url())![0]

/** De PNG a WebP, que pesa mucho menos, con el propio navegador: sin otra dependencia. */
async function toWebp(page: Page, png: Buffer): Promise<Buffer> {
  const url = await page.evaluate<string>(`(async () => {
    const image = new Image()
    image.src = 'data:image/png;base64,${png.toString('base64')}'
    await image.decode()
    const canvas = document.createElement('canvas')
    canvas.width = image.naturalWidth
    canvas.height = image.naturalHeight
    canvas.getContext('2d').drawImage(image, 0, 0)
    return canvas.toDataURL('image/webp', 0.88)
  })()`)
  return Buffer.from(url.split(',')[1], 'base64')
}

/** Que no quede nada cargando y que los gráficos se hayan ajustado a su ancho. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await expect(page.getByText(/^Cargando|^Calculando/)).toHaveCount(0, { timeout: 60_000 })
  await page.waitForTimeout(700)
}

/** `page`: con la sesión abierta y en la empresa que tiene Online Retail confirmado. */
export async function captureLanding(browser: Browser, page: Page) {
  mkdirSync(OUT, { recursive: true })
  const storageState = await page.context().storageState()
  const start = page.url()
  await Promise.all((Object.keys(SIZES) as Size[]).map(async (size) => {
    const context = await browser.newContext({
      baseURL: new URL(start).origin, storageState, viewport: SIZES[size], deviceScaleFactor: 2,
      locale: 'es-ES', hasTouch: size === 'phone', isMobile: size === 'phone',
    })
    const tab = await context.newPage()
    const blank = await browser.newPage()
    const save = async (name: string, colorScheme: string, png: Buffer) =>
      writeFileSync(path.join(OUT, `${name}-${size}-${colorScheme}.webp`), await toWebp(blank, png))
    const inScheme = async (colorScheme: 'light' | 'dark') => {
      await tab.emulateMedia({ colorScheme, reducedMotion: 'reduce' })
      await settle(tab)
    }

    await tab.goto(start)
    await tab.setViewportSize(PANEL[size])
    await openPanel(tab)
    for (const scheme of SCHEMES) {
      await inScheme(scheme)
      await save('panel', scheme, await tab.screenshot())
    }

    await tab.setViewportSize(SIZES[size])
    for (const shot of SHOTS) {
      const first = await shot.open(tab, size)
      await expect(first).toBeVisible({ timeout: 60_000 })
      // Fijas en la pantalla: en una imagen de la página entera taparían lo de debajo.
      await tab.addStyleTag({ content: '.app > :not(main), .skip-link { visibility: hidden !important }' })
      for (const scheme of SCHEMES) {
        await inScheme(scheme)
        const box = (await first.boundingBox())!
        const y = box.y + (await tab.evaluate<number>('window.scrollY'))
        await save(shot.name, scheme, await tab.screenshot({
          fullPage: true, clip: { x: box.x, y, width: box.width, height: HEIGHT[size] },
        }))
      }
    }
    await context.close()
    await blank.close()
  }))
}
