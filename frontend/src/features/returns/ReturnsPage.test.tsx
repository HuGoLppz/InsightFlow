/** Pantalla «Devoluciones» (IMPROVEMENTS.md, mejora 11; D78). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { ReturnsPage } from './ReturnsPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const plain = (element: HTMLElement) => (element.textContent ?? '').replace(/\u00a0/g, ' ')

const figures = (sales: string, returned: string, cancelled: string, lines: number, rate: string | null,
                 price: string | null = null) =>
  ({ sales, returned, cancelled, sale_lines: lines, rate_pct: rate, price_discounts: price,
     undone: (Number(returned) + Number(cancelled)).toFixed(2) })

const EUR = { currency: 'EUR', ...figures('2000.00', '150.00', '250.00', 80, '20.0', '12.50'),
              discounts: '8.00', net_sales: '1592.00', undone_without_product: '6.00' }

const FIRST = [
  { product_ref: 'B', product_name: null, ...figures('168.00', '0.00', '168.00', 1, null) },
  { product_ref: 'A', product_name: 'Taza', ...figures('100.00', '130.00', '20.00', 10, '150.0', '3.00') },
]
const CATEGORIES = [
  { key: 'label:hogar', category: 'Hogar', ...figures('100.00', '20.00', '0.00', 10, '20.0') },
  { key: 'none', category: null, ...figures('5.00', '0.00', '0.00', 1, null) },
]
const POINTS = [
  { period_start: '2011-10-01', ...figures('900.00', '50.00', '0.00', 40, '5.6'), discounts: '8.00' },
  { period_start: '2011-11-01', ...figures('3.00', '100.00', '250.00', 1, null), discounts: '0.00' },
]

function routes({ blocks = [EUR], products = FIRST, categories = CATEGORIES, points = POINTS }: {
  blocks?: unknown[], products?: unknown[], categories?: unknown[], points?: unknown[],
} = {}) {
  const param = (call: Call, name: string) => call.url.searchParams.get(name)
  return fakeFetch({
    'GET /companies/c1/indicators/coverage': () =>
      json(200, { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }),
    'GET /companies/c1/countries': () => json(200, {
      timezone: 'Europe/Madrid', date_from: '2010-12-10', date_to: '2011-12-09', definitions: {}, by_currency: [] }),
    'GET /companies/c1/returns': (call) => json(200, {
      timezone: 'Europe/Madrid', date_from: param(call, 'date_from'), date_to: param(call, 'date_to'),
      by_currency: blocks, definitions: { rate: 'Puede pasar del 100 %.' } }),
    'GET /companies/c1/returns/evolution': (call) =>
      json(200, { currency: param(call, 'currency'), granularity: param(call, 'granularity'), points }),
    'GET /companies/c1/returns/products': (call) => json(200, param(call, 'cursor')
      ? { items: [{ product_ref: 'Z', product_name: 'Plato', ...figures('50.00', '1.00', '0.00', 12, '2.0') }],
          next_cursor: null }
      : { items: products, next_cursor: products.length > 0 ? 'siguiente' : null }),
    'GET /companies/c1/returns/categories': (call) => json(200, { currency: param(call, 'currency'), categories }),
  })
}

const rowsOf = (table: HTMLElement) =>
  within(table).getAllByRole('row').slice(1).map((row) => within(row).getAllByRole('cell').map(plain))

describe('pantalla «Devoluciones»', () => {
  it('va de lo vendido a las ventas netas, con devoluciones y anulaciones por separado', async () => {
    const fetch = routes()
    renderWithApi(<ReturnsPage company={company} />, fetch, { route: '/?periodo=last12m' })

    const block = await screen.findByRole('region', { name: 'Devoluciones en EUR' })
    const tile = (name: string) => plain(within(block).getByRole('group', { name }))
    expect(plain(block)).toContain('Vuelve el 20,0 % de lo vendido: 400 € de 2.000 €.')
    expect(tile('Tasa de devolución')).toContain('20,0 %')
    expect(tile('Devoluciones')).toContain('150,00 EUR')
    expect(tile('Anulaciones')).toContain('250,00 EUR')
    expect(tile('Descuentos')).toContain('8,00 EUR')
    expect(plain(block)).toMatch(/Se vendió por 2\.?000,00.*quedan 1\.?592,00.*de ventas netas/)
    expect(plain(block)).toMatch(/ya llevan restados 12,50.*de descuentos en el precio/)
    expect(screen.getByText('Puede pasar del 100 %.')).toBeInTheDocument()

    const asked = callsTo(fetch, 'GET /companies/c1/returns')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to')]).toEqual(['2010-12-10', '2011-12-09'])
  })

  it('lista los productos y no da tasa a los que tienen menos de 10 ventas', async () => {
    renderWithApi(<ReturnsPage company={company} />, routes())

    const table = await screen.findByRole('table', { name: /Productos con devoluciones o descuentos en EUR/ })
    expect(rowsOf(table)).toEqual([
      ['BB · 1 venta', '168,00', '0,00', '168,00', '168,00', '—', '—'],
      ['TazaA · 10 ventas', '100,00', '130,00', '20,00', '150,00', '150,0 %', '3,00'],
    ])
    expect(within(table).getByRole('link', { name: 'Taza' }))
      .toHaveAttribute('href', '/empresas/c1/productos?ver=productos&producto=A&moneda=EUR&nombre=Taza')
    expect(screen.getByText(/Sin tasa: con menos de 10 ventas/)).toBeInTheDocument()
    expect(screen.getByText(/No están en la lista/)).toHaveTextContent(/6,00/)

    await userEvent.click(screen.getByRole('button', { name: 'Ver más productos' }))
    await waitFor(() => expect(rowsOf(table)).toHaveLength(3))
    expect(screen.queryByRole('button', { name: 'Ver más productos' })).not.toBeInTheDocument()
  })

  it('se puede ordenar por tasa o por descuento', async () => {
    const fetch = routes()
    renderWithApi(<ReturnsPage company={company} />, fetch)
    const lastOrder = () => callsTo(fetch, 'GET /companies/c1/returns/products').at(-1)!.url.searchParams.get('order')
    const header = await screen.findByRole('columnheader', { name: 'Devuelto y anulado' })
    expect(header).toHaveAttribute('aria-sort', 'descending')

    await userEvent.click(screen.getByRole('button', { name: 'Tasa' }))
    expect(await screen.findByRole('table', { name: /de más a menos tasa de devolución/ })).toBeInTheDocument()
    await waitFor(() => expect(lastOrder()).toBe('rate'))
    await userEvent.click(screen.getByRole('button', { name: 'Descuento en el precio' }))
    expect(await screen.findByRole('table', { name: /de más a menos descuento en el precio/ })).toBeInTheDocument()
    expect(lastOrder()).toBe('price_discounts')
  })

  it('sin descuentos en el precio, ni los nombra ni deja ordenar por ellos', async () => {
    renderWithApi(<ReturnsPage company={company} />, routes({ blocks: [{ ...EUR, price_discounts: null }] }))

    const table = await screen.findByRole('table', { name: /^Productos con devoluciones en EUR/ })
    expect(within(table).queryByRole('columnheader', { name: 'Descuento en el precio' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Descuento en el precio' })).not.toBeInTheDocument()
    expect(screen.queryByText(/ya llevan/)).not.toBeInTheDocument()
  })

  it('la evolución tiene una tabla con todas las cifras de cada mes', async () => {
    const fetch = routes()
    renderWithApi(<ReturnsPage company={company} />, fetch, { route: '/?periodo=last12m' })

    const table = await screen.findByRole('table', { name: /por periodo, en EUR/ })
    expect(rowsOf(table)).toEqual([
      ['octubre de 2011', '900,00', '50,00', '0,00', '5,6 %', '8,00'],
      ['noviembre de 2011', '3,00', '100,00', '250,00', '—', '0,00'],
    ])
    await userEvent.click(within(screen.getByRole('group', { name: 'Agrupar por' }))
      .getByRole('button', { name: /Semana/ }))
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/returns/evolution').at(-1)!
      .url.searchParams.get('granularity')).toBe('week'))
  })

  it('avisa de los periodos incompletos solo si los hay', async () => {
    // El periodo de 12 meses empieza el 10 de diciembre: ese mes sale a medias.
    const december = { ...POINTS[0], period_start: '2010-12-01' }
    const { unmount } = renderWithApi(<ReturnsPage company={company} />, routes({ points: [december, ...POINTS] }),
                                      { route: '/?periodo=last12m' })
    expect(await screen.findByText(/son periodos incompletos/)).toBeInTheDocument()
    unmount()

    renderWithApi(<ReturnsPage company={company} />, routes(), { route: '/?periodo=last12m' })
    await screen.findByRole('table', { name: /por periodo/ })
    expect(screen.queryByText(/son periodos incompletos/)).not.toBeInTheDocument()
  })

  it('también por categoría', async () => {
    renderWithApi(<ReturnsPage company={company} />, routes())
    await userEvent.click(await screen.findByRole('button', { name: 'Categorías' }))

    const table = await screen.findByRole('table', { name: /Categorías en EUR/ })
    expect(rowsOf(table).map((cells) => [cells[0], cells[2], cells[5]])).toEqual([
      ['Hogar10 ventas', '20,00', '20,0 %'], ['Sin categoría1 venta', '0,00', '—']])
    expect(screen.queryByRole('table', { name: /Productos con devoluciones/ })).not.toBeInTheDocument()
  })

  it('dice que el archivo no trae categorías', async () => {
    renderWithApi(<ReturnsPage company={company} />, routes({ categories: [CATEGORIES[1]] }))
    await userEvent.click(await screen.findByRole('button', { name: 'Categorías' }))
    expect(await screen.findByText(/no traen categoría/)).toBeInTheDocument()
  })

  it('sin nada devuelto, lo dice en vez de dibujar un gráfico vacío', async () => {
    renderWithApi(<ReturnsPage company={company} />, routes({
      blocks: [{ ...EUR, ...figures('50.00', '0.00', '0.00', 5, null), undone_without_product: '0.00' }],
      products: [], points: [{ ...POINTS[0], returned: '0.00' }],
    }))

    expect(await screen.findByText('No hay devoluciones ni anulaciones en este periodo.')).toBeInTheDocument()
    expect(await screen.findByText(/^Ningún producto tiene devoluciones/)).toBeInTheDocument()
    expect(plain(screen.getByRole('group', { name: 'Tasa de devolución' }))).toMatch(/No disponible.*al menos 10 ventas/)
    expect(screen.queryByText(/No están en la lista/)).not.toBeInTheDocument()
  })

  it('no suma monedas distintas', async () => {
    renderWithApi(<ReturnsPage company={company} />, routes({ blocks: [EUR, { ...EUR, currency: 'USD' }] }))
    expect(await screen.findByRole('region', { name: 'Devoluciones en USD' })).toBeInTheDocument()
    expect(screen.getByText(/Hay ventas en 2 monedas/)).toBeInTheDocument()
  })
})

describe('en otros idiomas', () => {
  it.each(['en', 'fr'] as const)('en %s no queda nada en español', async (language) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = renderWithApi(<ReturnsPage company={company} />, routes())
      await settled(container)
      expect(leftovers(container, [company.name, 'Puede pasar del 100 %.'])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })

  it('por promociones, cada una con sus pedidos enteros, y dice que no se suman (D123)', async () => {
    const promotion = (key: string, name: string | null, orders: number | null, price: string | null, net: string) => ({
      key, name, orders, discounts: '10.00', price_discounts: price, net_sales: net, average_order_value: '80.00', margin: null })
    const base = routes()
    const extra = fakeFetch({ 'GET /companies/c1/returns/promotions': () => json(200, {
      timezone: 'Europe/Madrid', date_from: '2010-12-10', date_to: '2011-12-09', definitions: { orders: 'Aunque no descontara nada.' },
      by_currency: [{ currency: 'EUR', promoted_orders: 2, promoted_net_sales: '160.00', promotions: [
        promotion('label:verano10', 'VERANO10', 2, '5.00', '160.00'), promotion('none', null, null, null, '900.00')] }] }) })
    const fetch: typeof base = Object.assign(((input: RequestInfo | URL, init?: RequestInit) =>
      (String(input).includes('/returns/promotions') ? extra : base)(input, init)) as typeof base, base)
    renderWithApi(<ReturnsPage company={company} />, fetch, { route: '/?ver=promociones' })

    const table = await screen.findByRole('table', { name: /^Promociones en EUR/ })
    expect(rowsOf(table).map((row) => row.slice(0, 5))).toEqual([
      ['Sin motivo', '—', '10,00', '—', '900,00'], ['VERANO10', '2', '10,00', '5,00', '160,00']])
    expect(screen.getByText(/las filas no se pueden sumar/)).toHaveTextContent('2 pedidos llevaron alguna promoción')
  })
})
