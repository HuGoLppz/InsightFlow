/** Pantalla «Productos» (InsightFlow.md §7.2, D34 y D35), con el filtro por país (§7.3). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ProductsPage } from './ProductsPage'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const coverage = { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }

const product = (ref: string, name: string | null, names: number, net: string, units: string | null) =>
  ({ product_ref: ref, product_name: name, names, net_sales: net, units })

const FIRST_PAGE = [
  product('22423', 'REGENCY CAKESTAND 3 TIER', 1, '164762.19', '13032'),
  product('85123A', 'WHITE HANGING HEART T-LIGHT HOLDER', 2, '99846.98', '35374'),
  product('M', 'Manual', 3, '50000.00', null),
]

function summaryFor(call: Call) {
  const p = call.url.searchParams
  return json(200, {
    timezone: 'Europe/Madrid', date_from: p.get('date_from'), date_to: p.get('date_to'),
    country: p.get('country'),
    by_currency: [{ currency: 'GBP', products: 3813, net_sales: '9792708.88', discounts: '-5696.22',
                    lines_without_product: 2, net_sales_without_product: '15.00' }],
    definitions: { net_sales: 'Ventas + anulaciones + devoluciones del producto.' },
  })
}

function listFor(call: Call) {
  const cursor = call.url.searchParams.get('cursor')
  return json(200, cursor
    ? { items: [product('47566', 'PARTY BUNTING', 1, '98302.98', '18022')], next_cursor: null }
    : { items: FIRST_PAGE, next_cursor: 'siguiente' })
}

function evolutionFor(call: Call) {
  const p = call.url.searchParams
  return json(200, {
    currency: p.get('currency'), product_ref: p.get('product_ref'), country: p.get('country'),
    granularity: p.get('granularity'), points: [{ period_start: '2011-11-01', net_sales: '1000.00' }],
  })
}

const countries = (call: Call) => json(200, {
  timezone: 'Europe/Madrid', date_from: call.url.searchParams.get('date_from'),
  date_to: call.url.searchParams.get('date_to'), definitions: {},
  by_currency: [{ currency: 'GBP', net_sales: '100.00', countries: [
    { key: 'GB', country_code: 'GB', country_label: null, net_sales: '90.00', share_pct: '90.0', orders: 9, customers: 9 },
    { key: 'FR', country_code: 'FR', country_label: null, net_sales: '10.00', share_pct: '10.0', orders: 1, customers: 1 },
  ] }],
})

function routes() {
  return fakeFetch({
    'GET /companies/c1/indicators/coverage': () => json(200, coverage),
    'GET /companies/c1/countries': countries,
    'GET /companies/c1/products/summary': summaryFor,
    'GET /companies/c1/products': listFor,
    'GET /companies/c1/products/evolution': evolutionFor,
  })
}

// La tabla aparece vacía mientras llegan los productos: se espera al primero.
async function table() {
  await screen.findByRole('button', { name: 'Ver la evolución de REGENCY CAKESTAND 3 TIER' })
  return screen.getByRole('table', { name: /Productos en GBP/ })
}
const lastCall = (fetch: ReturnType<typeof routes>, route: string) =>
  callsTo(fetch, `GET /companies/c1/products${route}`).at(-1)!.url.searchParams

describe('pantalla de productos', () => {
  it('abre con los 12 meses que terminan en la última venta, por ventas netas', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch)

    const rows = within(await table()).getAllByRole('row').slice(1)
    const asked = lastCall(fetch, '')
    expect([asked.get('date_from'), asked.get('date_to'), asked.get('order'), asked.get('currency')])
      .toEqual(['2010-12-10', '2011-12-09', 'net_sales', 'GBP'])
    expect(plain(rows[0].textContent)).toContain('REGENCY CAKESTAND 3 TIER')
    expect(plain(rows[0].textContent)).toContain('164.762,19')
    expect(plain(rows[0].textContent)).toContain('13.032')
    expect(plain(rows[1].textContent)).toContain('85123A · 2 descripciones')
    expect(within(rows[2]).getAllByRole('cell').at(-2)).toHaveTextContent('—')     // Sin unidades.
  })

  it('explica lo que la lista no incluye (D34)', async () => {
    renderWithApi(<ProductsPage company={company} />, routes())

    const block = await screen.findByRole('region', { name: 'Productos en GBP' })
    const text = plain(block.textContent)
    expect(text).toContain('3.813 productos')
    expect(text).toContain('9.792.708,88 GBP')
    expect(text).toContain('-5.696,22 GBP')
    expect(text).toContain('15,00 GBP')
  })

  it('ordena por unidades', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch)
    await table()

    await userEvent.click(screen.getByRole('button', { name: 'Unidades' }))

    await screen.findByRole('button', { name: 'Unidades', pressed: true })
    expect(lastCall(fetch, '').get('order')).toBe('units')
  })

  it('filtra por el país de la dirección y deja quitar el filtro', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?pais=FR' })
    await table()

    expect(screen.getByLabelText('País')).toHaveDisplayValue('Francia')
    expect(lastCall(fetch, '').get('country')).toBe('FR')
    expect(lastCall(fetch, '/summary').get('country')).toBe('FR')

    await userEvent.selectOptions(screen.getByLabelText('País'), 'Todos los países')

    await screen.findByRole('option', { name: 'Todos los países', selected: true })
    expect(lastCall(fetch, '').get('country')).toBeNull()
  })

  it('enseña la evolución del primer producto y cambia al elegir otro', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?pais=FR' })

    expect(await screen.findByRole('heading', { name: 'Evolución de las ventas netas: REGENCY CAKESTAND 3 TIER' }))
      .toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Ver la evolución de WHITE HANGING HEART T-LIGHT HOLDER' }))

    expect(await screen.findByRole('heading', { name: 'Evolución de las ventas netas: WHITE HANGING HEART T-LIGHT HOLDER' }))
      .toBeInTheDocument()
    const asked = lastCall(fetch, '/evolution')
    expect([asked.get('product_ref'), asked.get('country')]).toEqual(['85123A', 'FR'])
  })

  it('pide la página siguiente', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch)
    await table()

    await userEvent.click(screen.getByRole('button', { name: 'Ver más productos' }))

    expect(await screen.findByText('PARTY BUNTING')).toBeInTheDocument()
    expect(lastCall(fetch, '').get('cursor')).toBe('siguiente')
    expect(screen.queryByRole('button', { name: 'Ver más productos' })).not.toBeInTheDocument()
  })

  it('sin ventas confirmadas, invita a importar', async () => {
    renderWithApi(<ProductsPage company={company} />, fakeFetch({
      'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
    }))

    expect(await screen.findByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeInTheDocument()
  })
})
