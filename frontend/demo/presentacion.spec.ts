/**
 * Lo que enseña la página de presentación (T53, D136), sacado de la aplicación de verdad:
 *
 *   - `src/landing/mapData.json`: el mapa de la portada, doce meses completos, de la misma ruta
 *     de la API que usa «Hoy»;
 *   - `src/landing/images/`: las pantallas, en claro y en oscuro, para pantalla ancha y móvil.
 *
 * Cada imagen es un nombre de `SHOTS`; para añadir otra, se añade aquí y se usa en
 * src/landing/content.ts. Ver presentacion.config.ts.
 */

import { expect, test, type Browser, type Locator, type Page } from '@playwright/test'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'

const LANDING = path.resolve(import.meta.dirname, '..', 'src', 'landing')
const seed = JSON.parse(readFileSync(path.join(import.meta.dirname, 'seed.json'), 'utf-8'))

const SCHEMES = ['light', 'dark'] as const
const SIZES = { wide: { width: 1120, height: 1000 }, phone: { width: 390, height: 844 } }
type Size = keyof typeof SIZES
/** El alto de las imágenes: iguales, para que la página no salte al cambiar de pregunta. */
const HEIGHT: Record<Size, number> = { wide: 700, phone: 640 }

type Shot = {
  name: string
  /** Lo que va detrás de «/empresas/<id>». */
  url: string
  /** Lo primero que sale en la imagen, que va de lado a lado de la pantalla. Sin él, desde arriba. */
  from?: (page: Page) => Locator
  /** Cuántas veces más ancha se captura, para que quepa más; la imagen guarda su proporción. */
  wider?: number
}

const SHOTS: Shot[] = [
  { name: 'hoy', url: '', wider: 1.16 },
  { name: 'perdidos', url: '/clientes?periodo=last12m&ver=recuperar',
    from: (page) => page.getByRole('region', { name: 'Clientes que se están perdiendo' }) },
  { name: 'productos', url: '/productos?periodo=last12m',
    from: (page) => page.getByText(/ de ventas netas en \d+ modelos/) },
  { name: 'retencion', url: '/clientes?periodo=last12m&ver=comportamiento',
    from: (page) => page.getByRole('region', { name: 'Cuántos clientes vuelven' }) },
  { name: 'devoluciones', url: '/ventas/devoluciones?periodo=last12m',
    from: (page) => page.getByText(/^Vuelve el /) },
  { name: 'paises', url: '/ventas/paises?periodo=last12m',
    from: (page) => page.getByText(/ de ventas netas en \d+ países/) },
]

test('lo que enseña la presentación', async ({ page, browser }) => {
  await page.goto('/entrar')
  await page.getByLabel('Email').fill(seed.users[0].email)
  await page.getByLabel('Contraseña').fill(seed.password)
  await page.getByRole('button', { name: 'Entrar' }).click()
  await page.getByRole('link', { name: /Lindera Moda/ }).click()
  await expect(page).toHaveURL(/\/empresas\//)
  const company = /\/empresas\/([^/?#]+)/.exec(page.url())![1]
  await saveMap(page, company)
  if (!process.env.SOLO_MAPA) await saveShots(browser, page, company)
})

/* --- El mapa de la portada --------------------------------------------------------------- */

type Cell = { net_sales: string, previous: string | null, change_pct: string | null, level: number | null }
type Block = { stores: { name: string | null }[], rows: { name: string | null, cells: Cell[] }[] }

/** Los doce últimos meses completos, y antes el que hace falta para comparar el primero: [primer día, último día]. */
function lastMonths(): [from: string, to: string][] {
  const iso = (day: Date) => day.toISOString().slice(0, 10)
  const now = new Date()
  return Array.from({ length: 13 }, (_, i) => {
    const month = now.getUTCMonth() - 13 + i
    return [iso(new Date(Date.UTC(now.getUTCFullYear(), month, 1))),
            iso(new Date(Date.UTC(now.getUTCFullYear(), month + 1, 0)))]
  })
}

/** Los mismos saltos que `LEVELS`, en backend/app/services/movers.py (T58). */
const levelOf = (change: number) => Math.sign(change) * [3, 15, 35].filter((start) => Math.abs(change) >= start).length

async function saveMap(page: Page, company: string) {
  const [first, ...months] = lastMonths()
  // Con el mes anterior, y no con el año anterior: así se ven las temporadas.
  const blocks: Block[] = await Promise.all(months.map(async ([from, to], i) => {
    const [otherFrom, otherTo] = i === 0 ? first : months[i - 1]
    const response = await page.request.get(`/api/companies/${company}/today/movers?date_from=${from}&date_to=${to}`
      + `&compare=custom&compare_from=${otherFrom}&compare_to=${otherTo}`)
    expect(response.ok(), await response.text()).toBe(true)
    return (await response.json()).by_currency[0]
  }))
  // Solo lo que sale todos los meses: así las filas y las columnas no se mueven.
  const everyMonth = (names: (block: Block) => (string | null)[]) =>
    names(blocks.at(-1)!).filter((name) => name !== null && blocks.every((block) => names(block).includes(name)))
  const rows = everyMonth((block) => block.rows.map(({ name }) => name))
  const stores = everyMonth((block) => block.stores.map(({ name }) => name))
  const data = {
    rows, stores,
    months: blocks.map((block, i) => {
      const totals = block.rows.map(({ cells }) => cells[0])
      const now = totals.reduce((sum, { net_sales }) => sum + Number(net_sales), 0)
      const before = totals.reduce((sum, { previous }) => sum + Number(previous), 0)
      return {
        month: months[i][0].slice(0, 7),
        // El mes entero, para su casilla del año.
        level: levelOf(Math.round((now / before - 1) * 1000) / 10),
        // Una fila por categoría: todas las tiendas y después cada una, con [cambio en %, color].
        cells: rows.map((row) => {
          const { cells } = block.rows.find(({ name }) => name === row)!
          return [cells[0], ...stores.map((store) => cells[1 + block.stores.findIndex(({ name }) => name === store)])]
            .map(({ net_sales, change_pct, level }) =>
              [change_pct === null ? (Number(net_sales) > 0 ? 'new' : null) : Math.round(Number(change_pct)), level ?? 0])
        }),
      }
    }),
  }
  expect(rows.length).toBeGreaterThan(4)
  expect(stores.length).toBeGreaterThan(2)
  const lines = data.months.map((month) => `    ${JSON.stringify(month)}`).join(',\n')
  writeFileSync(path.join(LANDING, 'mapData.json'),
                `{\n  "rows": ${JSON.stringify(rows)},\n  "stores": ${JSON.stringify(stores)},\n  "months": [\n${lines}\n  ]\n}\n`)
}

/* --- Las pantallas ------------------------------------------------------------------------- */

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
    return canvas.toDataURL('image/webp', 0.86)
  })()`)
  return Buffer.from(url.split(',')[1], 'base64')
}

/** Que no quede nada cargando y que los gráficos se hayan ajustado a su ancho. */
async function settle(page: Page) {
  await page.waitForLoadState('networkidle')
  await expect(page.getByText(/^Cargando|^Calculando/)).toHaveCount(0, { timeout: 60_000 })
  await page.waitForTimeout(700)
}

async function saveShots(browser: Browser, page: Page, company: string) {
  const out = path.join(LANDING, 'images')
  mkdirSync(out, { recursive: true })
  const storageState = await page.context().storageState()
  const origin = new URL(page.url()).origin
  await Promise.all((Object.keys(SIZES) as Size[]).map(async (size) => {
    const context = await browser.newContext({
      baseURL: origin, storageState, viewport: SIZES[size], deviceScaleFactor: size === 'wide' ? 1.5 : 2,
      locale: 'es-ES', timezoneId: 'Europe/Madrid', reducedMotion: 'reduce',
      hasTouch: size === 'phone', isMobile: size === 'phone',
    })
    const tab = await context.newPage()
    const blank = await browser.newPage()
    for (const { name, url, from, wider = 1 } of SHOTS) {
      const scale = size === 'wide' ? wider : 1
      const [width, height] = [SIZES[size].width, HEIGHT[size]].map((side) => Math.round(side * scale))
      await tab.setViewportSize({ width, height: SIZES[size].height })
      await tab.goto(`/empresas/${company}${url}`)
      const first = from?.(tab)
      if (first) {
        await expect(first).toBeVisible({ timeout: 60_000 })
        // Fijas en la pantalla: en una imagen de la página entera taparían lo de debajo.
        await tab.addStyleTag({ content: '.app > :not(main), .filter-bar, .skip-link { visibility: hidden !important }' })
      }
      for (const colorScheme of SCHEMES) {
        await tab.emulateMedia({ colorScheme, reducedMotion: 'reduce' })
        await settle(tab)
        const y = first ? (await first.boundingBox())!.y + (await tab.evaluate<number>('window.scrollY')) - 12 : 0
        const png = await tab.screenshot({
          fullPage: true, clip: { x: 0, y, width, height },
        })
        writeFileSync(path.join(out, `${name}-${size}-${colorScheme}.webp`), await toWebp(blank, png))
      }
    }
    await context.close()
    await blank.close()
  }))
}
