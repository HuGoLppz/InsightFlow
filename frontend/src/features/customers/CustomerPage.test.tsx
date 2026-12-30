/** La ficha de un cliente (D73). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company, countriesFor, regionsFor } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { choosePeriod } from '../../test/filters'
import { CustomerPage } from './CustomerPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')
const BASE = 'GET /companies/c1/customers'
const FROM_LIST = '/?cliente=ana%2F1&moneda=EUR&desde=2026-01-01&hasta=2026-06-30'

const indicator = (value: string | number) => ({ value, available: true, reason: null })

function detailFor(call: Call, overrides: Record<string, unknown> = {}) {
  const p = call.url.searchParams
  return json(200, {
    customer_ref: p.get('customer'), currency: p.get('currency'), currencies: ['EUR', 'USD'],
    date_from: p.get('date_from'), date_to: p.get('date_to'),
    indicators: { currency: p.get('currency'), net_sales: indicator('1234.50'), orders: indicator(3),
                  units: indicator('12'), average_order_value: indicator('411.50') },
    first_purchase: '2025-02-01', last_purchase: '2026-06-10', recency_days: 20,
    granularity: p.get('granularity'), points: [{ period_start: '2026-06-01', net_sales: '1234.50' }],
    definitions: { net_sales: 'Ventas netas (D1).' }, ...overrides,
  })
}

const segmentRow = { customer_ref: 'ana/1', last_purchase: '2026-06-10', recency_days: 20, frequency: 2,
                     monetary: '900.00', r_score: 5, f_score: 3, m_score: 4, segment: 4 }

const rhythmFor = (overrides: Record<string, unknown> = {}) => ({
  last_day: '2026-06-30', purchase_days: 9, first_purchase: '2025-02-01', last_purchase: '2026-06-10',
  days_without: 20, usual_interval_days: '18', state: 'usual',
  definitions: { usual_interval: 'La mediana de los días entre sus compras.' }, ...overrides,
})

function routes(extra: Record<string, (call: Call) => Response> = {}) {
  return {
    'GET /companies/c1/indicators/coverage': () =>
      json(200, { timezone: 'Europe/Madrid', first_day: '2025-01-15', last_day: '2026-06-30' }),
    'GET /companies/c1/countries': countriesFor, 'GET /companies/c1/regions': regionsFor,
    [`${BASE}/detail`]: (call: Call) => detailFor(call),
    [`${BASE}/segment`]: () => json(200, { customer: segmentRow, group: 'Compran a menudo', reason: null }),
    [`${BASE}/rhythm`]: () => json(200, rhythmFor()),
    [`${BASE}/dropped-products`]: () => json(200, {
      last_day: '2026-06-30', total: 0, items: [], next_cursor: null, definitions: {} }),
    [`${BASE}/products`]: () => json(200, { next_cursor: null, items: [
      { product_ref: 'A', product_name: 'Taza', names: 1, net_sales: '700.00', units: '10' }] }),
    [`${BASE}/documents`]: (call: Call) => json(200, call.url.searchParams.get('cursor')
      ? { next_cursor: null, items: [
        { document_id: null, day: null, is_order: true, lines: 2, units: null, net_sales: '5.00' }] }
      : { next_cursor: 'k1', items: [
        { document_id: 'D1', day: '2026-06-12', is_order: false, lines: 1, units: '-1', net_sales: '-50.00' },
        { document_id: 'F2', day: '2026-06-10', is_order: true, lines: 4, units: '3', net_sales: '300.00' }] }),
    ...extra,
  }
}

describe('ficha de cliente', () => {
  it('se abre con toda su historia y el grupo del periodo de «Clientes»', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomerPage company={company} />, fetch, { route: FROM_LIST })

    expect(await screen.findByRole('heading', { name: 'Cliente ana/1' })).toBeInTheDocument()
    expect(plain((await screen.findByRole('region', { name: 'Sus cifras' })).textContent)).toContain('1.234,50 €')
    expect(await screen.findByText('«Compran a menudo»')).toBeInTheDocument()
    expect(screen.getByText(/Es el del periodo elegido en «Clientes», del 01\/01\/2026 al 30\/06\/2026/)).toBeInTheDocument()

    const asked = (what: string) => Object.fromEntries(callsTo(fetch, `${BASE}/${what}`)[0].url.searchParams)
    expect(asked('detail')).toMatchObject({ customer: 'ana/1', currency: 'EUR',
                                            date_from: '2025-01-15', date_to: '2026-06-30' })
    expect(asked('segment')).toMatchObject({ date_from: '2026-01-01', date_to: '2026-06-30' })
  })

  it('con el código de un cliente unido a otro, es la del principal y dice qué códigos reúne (D118)', async () => {
    renderWithApi(<CustomerPage company={company} />, fakeFetch(routes({
      [`${BASE}/detail`]: (call) => detailFor(call, { customer_ref: 'ana/9' }),
      'GET /companies/c1/merges/group': () => json(200, { main_code: 'ana/9', codes: [{ code: 'ana/1', name: null }] }),
    })), { route: FROM_LIST })

    expect(await screen.findByRole('heading', { name: 'Cliente ana/9' })).toBeInTheDocument()
    expect(await screen.findByText('Reúne las ventas de varios códigos: ana/9 (el principal), ana/1.')).toBeInTheDocument()
  })

  it('al acotar el periodo cambian las cifras, pero no el grupo', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomerPage company={company} />, fetch, { route: FROM_LIST })
    await screen.findByText('«Compran a menudo»')

    await userEvent.click(screen.getByText('Cambiar'))
    await choosePeriod('Últimos 30 días')

    expect(await screen.findByText('01/06/2026 – 30/06/2026')).toBeInTheDocument()
    expect(callsTo(fetch, `${BASE}/products`).at(-1)!.url.searchParams.get('date_from')).toBe('2026-06-01')
    expect(callsTo(fetch, `${BASE}/segment`)).toHaveLength(1)
  })

  it.each([
    [{}, 'Compra cada 18 días. Lleva 20 días sin comprar.', 'Es normal en este cliente.'],
    [{ days_without: 60, state: 'late' }, 'Compra cada 18 días. Lleva 60 días sin comprar.', /más del doble de lo habitual en este cliente: se está perdiendo/],
    [{ days_without: 400, state: 'gone' }, 'Compra cada 18 días. Lleva 400 días sin comprar.', /se ha perdido/],
    [{ days_without: 1, state: 'first', usual_interval_days: null, purchase_days: 1 }, 'Ha comprado un solo día. Lleva 1 día sin comprar.', /Aún no se puede saber/],
    [{ days_without: 0, state: 'few', purchase_days: 2 }, 'Ha comprado dos días. Compró el último día con ventas.', /Aún no se puede saber/],
  ])('empieza por cada cuánto compra y si lo que lleva es normal (D132): %o', async (rhythm, title, verdict) => {
    const fetch = fakeFetch(routes({ [`${BASE}/rhythm`]: () => json(200, rhythmFor(rhythm)) }))
    renderWithApi(<CustomerPage company={company} />, fetch, { route: `${FROM_LIST}&pais=ES` })

    const section = await screen.findByRole('region', { name: 'Cada cuánto compra' })
    expect(await within(section).findByRole('heading', { level: 2, name: title })).toBeInTheDocument()
    expect(within(section).getByText(verdict)).toBeInTheDocument()
    // Va antes que los filtros, que están plegados, y no depende del periodo.
    const filters = screen.getByText('Cambiar').closest('details')!
    expect(section.compareDocumentPosition(filters) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(callsTo(fetch, `${BASE}/rhythm`).map((c) => c.url.search)).toEqual(['?country=ES&currency=EUR&customer=ana%2F1'])
  })

  it('sin compras en ese lugar, lo dice en vez del ritmo', async () => {
    renderWithApi(<CustomerPage company={company} />, fakeFetch(routes({
      [`${BASE}/rhythm`]: () => json(200, rhythmFor({ purchase_days: 0, first_purchase: null, last_purchase: null,
                                                      days_without: null, usual_interval_days: null, state: null })),
    })), { route: FROM_LIST })
    expect(await screen.findByText('No ha comprado nada en EUR con estos filtros.')).toBeInTheDocument()
  })

  it('cada producto y cada pedido llevan a su ficha', async () => {
    renderWithApi(<CustomerPage company={company} />, fakeFetch(routes()), { route: FROM_LIST })
    expect(await screen.findByRole('link', { name: 'F2' })).toHaveAttribute('href', '/empresas/c1/ventas/pedido?numero=F2')
    expect(await screen.findByRole('link', { name: 'Taza' })).toHaveAttribute('href', expect.stringMatching(/producto=A&nombre=Taza&moneda=EUR$/))
  })

  it('distingue los pedidos de las devoluciones y pide más páginas', async () => {
    renderWithApi(<CustomerPage company={company} />, fakeFetch(routes()), { route: FROM_LIST })

    const table = await screen.findByRole('table', { name: /Pedidos y devoluciones/ })
    expect(await within(table).findByRole('row', { name: /^F2 10\/06\/2026 Pedido/ })).toBeInTheDocument()
    expect(within(table).getByRole('row', { name: /^D1 12\/06\/2026 Anulación, devolución o descuento/ })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Ver más documentos' }))

    expect(await within(table).findByRole('row', { name: /^Sin número de documento Varias/ })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ver más documentos' })).not.toBeInTheDocument()
  })

  it('cambia de moneda y vuelve a «Clientes» con su periodo y su lugar', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomerPage company={company} />, fetch, { route: `${FROM_LIST}&pais=ES` })

    await userEvent.click(await screen.findByRole('button', { name: 'USD' }))

    expect(await screen.findByRole('button', { name: 'USD', pressed: true })).toBeInTheDocument()
    expect(callsTo(fetch, `${BASE}/segment`).at(-1)!.url.searchParams.get('currency')).toBe('USD')
    expect(screen.getByRole('link', { name: '← Clientes' }))
      .toHaveAttribute('href', '/empresas/c1/clientes?desde=2026-01-01&hasta=2026-06-30&pais=ES')
  })

  it('sin compras en el periodo ni grupo, lo explica', async () => {
    renderWithApi(<CustomerPage company={company} />, fakeFetch(routes({
      [`${BASE}/detail`]: (call) => detailFor(call, { first_purchase: null, last_purchase: null, recency_days: null }),
      [`${BASE}/segment`]: () => json(200, { customer: null, group: null, reason: 'no tiene ventas en el periodo' }),
    })), { route: FROM_LIST })

    expect(await screen.findByText('No hizo ninguna compra en EUR en este periodo.')).toBeInTheDocument()
    expect(await screen.findByText('Sin grupo: no tiene ventas en el periodo.')).toBeInTheDocument()
  })

  it('enseña los productos que ha dejado de pedir, solo los suyos (D121)', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/customers/dropped-products': () => json(200, {
        last_day: '2011-12-09', total: 1, next_cursor: null, definitions: {},
        items: [{ customer_ref: 'x', product_ref: 'V1', product_name: 'Vela', purchase_days: 5,
                  usual_interval_days: '20', last_purchase: '2011-10-01', days_without: 69, net_sales: '80.00' }] }),
    }))
    renderWithApi(<CustomerPage company={company} />, fetch, { route: FROM_LIST })
    const section = await screen.findByRole('region', { name: 'Lo que ha dejado de pedir' })
    expect(await within(section).findByRole('link', { name: 'Vela' })).toHaveAttribute('href',
      expect.stringMatching(/\/productos\?.*ver=productos&producto=V1&nombre=Vela&moneda=EUR$/))
    expect(within(section).queryByRole('columnheader', { name: 'Cliente' })).not.toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/customers/dropped-products')[0].url.searchParams.get('customer')).toBeTruthy()
  })

  it('un cliente que no existe, o una dirección sin cliente, se explican', async () => {
    const { unmount } = renderWithApi(<CustomerPage company={company} />, fakeFetch(routes({
      [`${BASE}/detail`]: () => json(404, { detail: 'este cliente no tiene ventas confirmadas en la empresa' }),
    })), { route: FROM_LIST })
    expect(await screen.findByRole('alert')).toHaveTextContent('Este cliente no tiene ventas confirmadas')
    unmount()

    renderWithApi(<CustomerPage company={company} />, fakeFetch(routes()), { route: '/' })
    expect(await screen.findByText(/Falta el cliente/)).toBeInTheDocument()
  })
})

describe('en otros idiomas', () => {
  it.each(['en', 'fr'] as const)('en %s no queda nada en español', async (language) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = renderWithApi(<CustomerPage company={company} />, fakeFetch(routes()), { route: FROM_LIST })
      await settled(container)
      expect(leftovers(container, [company.name, 'Ventas netas (D1).', 'Unidades vendidas', 'Compran a menudo', 'La mediana de los días entre sus compras.'])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })
})
