/**
 * Los tres idiomas (D119) con la API de verdad: se recorre la aplicación en inglés y en
 * francés, con la empresa de ejemplo, que tiene datos en casi todas las pantallas. Busca
 * lo que se haya quedado en español y lo que se salga en un móvil estrecho.
 */

/// <reference lib="dom" />
/// <reference lib="dom.iterable" />
import { expect, test, type Page } from '@playwright/test'
import { carla, dario, logIn, seed } from './helpers.ts'

const SECTIONS = ['', '/avisos', '/productos', '/productos/existencias', '/ventas/paises', '/ventas/tiendas',
  '/ventas/devoluciones', '/clientes', '/ventas/horarios', '/informes/mes', '/informes', '/informes/impuestos',
  '/datos/cargas', '/datos/cuadrar', '/ajustes', '/ajustes/objetivos',
  '/ajustes/archivos', '/ajustes/conexiones', '/ajustes/miembros', '/ajustes/copia']

/** El botón que crea la empresa de ejemplo. */
const TRIES = [
  { language: 'en', locale: 'en-GB', user: carla, example: /example company/i },
  { language: 'fr', locale: 'fr-FR', user: dario, example: /exemple/i },
]

/** Lo que es de la empresa de ejemplo, o de los archivos de ejemplo de la presentación, y no se traduce. */
const DATA = ['Tienda de ejemplo', 'Tienda Norte', 'Tienda Centro', 'Tienda online', 'Lata para guardar café',
  'Cápsulas Amanecer, 20 unidades', 'Filtros de papel, 100 unidades', 'Unidades', 'Cliente',
  'tienda-costes.example', 'tienda-acceso.example']

/** Una petición desde la propia página, con su sesión. */
function send(page: Page, method: string, path: string, body?: object) {
  return page.evaluate(async ([verb, url, data]) => (await fetch(url!, {
    method: verb!, headers: { 'Content-Type': 'application/json' }, body: data,
  })).status, [method, path, body && JSON.stringify(body)])
}

/** Lo que parece español en lo que se ve y en lo que lee un lector de pantalla. */
function spanishLeft(page: Page) {
  return page.evaluate((data) => {
    const spanish = /[¿¡ñ]|(?<!\p{L})(el|los|las|del|para|por|más|sin|cada|está|hay|tienda|tiendas|empresa|ventas|archivo|datos|días|clientes?|productos?|pedidos?|unidades|meses|ayer|enero|agosto|diciembre)(?!\p{L})/iu
    const texts = new Set<string>()
    // Tampoco se miran las celdas ni los enlaces: suelen llevar datos.
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
    while (walker.nextNode()) {
      const node = walker.currentNode
      const inside = node.parentElement?.closest('td, dd, option, script, style, svg, a, select, .data')
      if (!inside) texts.add(node.textContent ?? '')
    }
    for (const element of document.querySelectorAll('*')) {
      for (const name of ['data-label', 'placeholder', 'title', 'alt']) texts.add(element.getAttribute(name) ?? '')
    }
    return [...texts].filter((text) => spanish.test(data.reduce((left, known) => left.replaceAll(known, ''), text)))
      .map((text) => text.trim())
  }, DATA)
}

for (const { language, locale, user, example } of TRIES) {
  test.describe(`en ${language}`, () => {
    test.use({ locale, viewport: { width: 320, height: 700 } })

    test('sin cuenta usa el idioma del navegador, y nada se queda en español ni se sale', async ({ page }) => {
      test.setTimeout(120_000)
      await page.goto('/')
      await expect(page.locator('html')).toHaveAttribute('lang', language)
      const problems: string[] = []
      const check = async (where: string) => {
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        await page.waitForLoadState('networkidle')
        for (const text of await spanishLeft(page)) problems.push(`${where}: «${text}»`)
        const extra = await page.evaluate<number>('document.documentElement.scrollWidth - document.documentElement.clientWidth')
        if (extra > 0) problems.push(`${where}: se sale ${extra} px`)
        if (process.env.E2E_SHOTS) {
          await page.screenshot({ path: `${process.env.E2E_SHOTS}/${language}-${where.replace(/\W/g, '') || 'panel'}.png`, fullPage: true })
        }
      }
      await check('presentación')

      // El formulario se rellena por su tipo: sus etiquetas están en otro idioma.
      await page.goto('/entrar')
      await check('entrada')
      await page.locator('input[type=email]').fill(user.email)
      await page.locator('input[type=password]').fill(seed.password)
      await page.locator('form button[type=submit]').click()
      // Con sesión manda el idioma de la cuenta, que ya puede tener el suyo.
      await expect(page).toHaveURL(/:\d+\/$/)
      expect(await send(page, 'PUT', '/api/auth/language', { language })).toBe(204)
      await page.reload()
      await expect(page.locator('html')).toHaveAttribute('lang', language)
      await page.getByRole('button', { name: example }).click({ timeout: 10_000 })
      await expect(page).toHaveURL(/\/empresas\/[\w-]+/)
      const company = page.url().match(/\/empresas\/[\w-]+/)![0]
      try {
        for (const section of SECTIONS) {
          await page.goto(company + section)
          await check(section || 'panel')
        }
        await page.goto('/ayuda')
        await check('ayuda')
      } finally {
        // Como estaban, para las demás pruebas.
        expect(await send(page, 'DELETE', `/api${company.replace('empresas', 'companies')}/example`)).toBe(204)
        expect(await send(page, 'PUT', '/api/auth/language', { language: 'es' })).toBe(204)
      }
      expect(problems).toEqual([])
    })
  })
}

test('cada persona elige su idioma y se queda guardado en su cuenta', async ({ page, browser }) => {
  await logIn(page, carla)
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()
  await page.getByLabel('Idioma').selectOption('fr')
  await expect(page.locator('html')).toHaveAttribute('lang', 'fr')

  // En otro navegador, en español, manda el de su cuenta.
  const other = await (await browser.newContext({ locale: 'es-ES' })).newPage()
  await logIn(other, carla)
  await expect(other.locator('html')).toHaveAttribute('lang', 'fr')
  await other.context().close()

  await page.getByLabel('Langue').selectOption('es')
  await expect(page.getByRole('heading', { name: 'Elige una empresa' })).toBeVisible()
})
