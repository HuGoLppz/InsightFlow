/** El informe mensual para imprimir (D90) y el envío por correo. */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { defaultMonth } from './month'
import { ReportMailCard } from './ReportMailCard'
import { ReportPage } from './ReportPage'
import { UnsubscribePage } from './UnsubscribePage'

const value = (v: string | number) => ({ value: v, available: true, reason: null })
const block = (net: string, orders: number) => ({
  currency: 'EUR', net_sales: value(net), orders: value(orders), units: value('8'),
  average_order_value: value('37.50'),
})

const reportRoutes = {
  'GET /companies/c1/indicators/coverage': () =>
    json(200, { timezone: 'Europe/Madrid', first_day: '2026-09-01', last_day: '2026-12-10' }),
  'GET /companies/c1/indicators': (call: Call) => json(200, {
    timezone: 'Europe/Madrid',
    current: { date_from: call.url.searchParams.get('date_from'), date_to: call.url.searchParams.get('date_to'), by_currency: [block('150.0000', 4)] },
    previous: { date_from: '2026-10-01', date_to: '2026-10-31', by_currency: [block('100.0000', 1)] },
    comparison_unavailable_reason: null, changes: [block('50', 300)], length_warning: 'x', definitions: {},
  }),
  'GET /companies/c1/indicators/evolution': () => json(200, {
    granularity: 'month', definition: '', series: [{ currency: 'EUR', points: [
      { period_start: '2026-10-01', net_sales: '100.0000' }, { period_start: '2026-11-01', net_sales: '150.0000' }] }],
  }),
  'GET /companies/c1/products': () => json(200, { next_cursor: null, items: [
    { product_ref: 'A1', product_name: 'Taza', names: 1, net_sales: '90.0000', units: '3' }] }),
  'GET /companies/c1/countries': () => json(200, { timezone: 'Europe/Madrid', date_from: '2026-11-01', date_to: '2026-11-30', definitions: {}, by_currency: [
    { currency: 'EUR', net_sales: '150.0000', countries: [
      { key: 'ES', country_code: 'ES', country_label: null, net_sales: '150.0000', share_pct: '100', orders: 4, customers: 2 }] }] }),
  'GET /companies/c1/new-customers': () => json(200, { timezone: 'Europe/Madrid', date_from: '2026-11-01', date_to: '2026-11-30', definitions: {}, by_currency: [
    { currency: 'EUR', history_from: '2026-09-01', history_days: 61, short_history: true,
      new: { customers: 1, share_pct: '50', net_sales: '40.0000', net_sales_share_pct: '26.7' },
      returning: { customers: 1, share_pct: '50', net_sales: '110.0000', net_sales_share_pct: '73.3' } }] }),
  'GET /companies/c1/segments': () => json(200, { currency: 'EUR', available: false, reason: 'hacen falta más clientes', k: null,
    customers: null, silhouette: null, stability: null, overall: null, groups: [], limitations: [], definitions: {} }),
  'GET /companies/c1/targets/progress': () => json(200, { month: '2026-11-01', last_day: '2026-12-10', places: [], items: [
    { currency: 'EUR', target: '200.00', net_sales: '150.0000', percent: '75.0', remaining: '50.0000', excess: '0' }] }),
  'GET /companies/c1/report-subscription': () => json(200, { available: false, frequency: null, email: 'olga@example.com' }),
}

describe('el mes con el que se abre', () => {
  it.each([
    ['2026-09-01', '2026-12-10', '2026-11'],
    ['2026-09-01', '2026-11-30', '2026-11'],
    ['2026-12-01', '2026-12-10', '2026-12'],    // No hay ningún mes completo.
    ['2025-01-05', '2026-01-10', '2025-12'],
  ])('datos del %s al %s → %s', (first, last, month) => {
    expect(defaultMonth(first, last)).toBe(month)
  })
})

describe('el informe mensual', () => {
  it('resume el último mes completo, frente al anterior', async () => {
    const fetch = fakeFetch(reportRoutes)
    renderWithApi(<ReportPage company={company} />, fetch)

    expect(await screen.findByRole('heading', { level: 2, name: 'Informe de noviembre de 2026' })).toBeInTheDocument()
    const figures = await screen.findByRole('table', { name: 'Cifras del mes en EUR' })
    const sales = within(figures).getByRole('row', { name: /Ventas netas/ })
    expect(sales).toHaveTextContent('150,00 EUR')
    expect(sales).toHaveTextContent('100,00 EUR')
    expect(sales).toHaveTextContent('+50,0 %')
    expect(await screen.findByRole('table', { name: 'Mejores productos en EUR' })).toHaveTextContent('Taza')
    expect(await screen.findByRole('table', { name: 'Países en EUR' })).toHaveTextContent('España')
    expect(await screen.findByRole('table', { name: 'Clientes nuevos y recurrentes en EUR' })).toHaveTextContent('Recurrentes')
    expect(await screen.findByRole('table', { name: 'Ventas netas por mes en EUR' })).toHaveTextContent('octubre de 2026')
    expect(screen.getByRole('img', { name: /Ventas netas por mes en EUR/ })).toBeInTheDocument()
    expect(screen.getByText(/75,0 % del objetivo/)).toBeInTheDocument()

    const asked = callsTo(fetch, 'GET /companies/c1/indicators')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to'), asked.get('compare'), asked.get('compare_from'), asked.get('compare_to')])
      .toEqual(['2026-11-01', '2026-11-30', 'custom', '2026-10-01', '2026-10-31'])
  })

  it('lleva las notas del mes (D104)', async () => {
    const fetch = fakeFetch({ ...reportRoutes, 'GET /companies/c1/notes': () => json(200, [
      { id: 'n1', date_from: '2026-11-03', date_to: '2026-11-03', text: 'Obras en la calle', author_name: 'Ana', can_edit: true }]) })
    renderWithApi(<ReportPage company={company} />, fetch)

    const notes = await screen.findByRole('region', { name: 'Notas del mes' })
    expect(notes).toHaveTextContent('03/11/2026: Obras en la calle')
    const asked = callsTo(fetch, 'GET /companies/c1/notes')[0].url.search
    expect(asked).toBe('?date_from=2026-11-01&date_to=2026-11-30')
  })

  it('el mes se elige, y el que va en la dirección manda', async () => {
    const fetch = fakeFetch(reportRoutes)
    renderWithApi(<ReportPage company={company} />, fetch, { route: '/?mes=2026-10' })

    expect(await screen.findByRole('heading', { level: 2, name: 'Informe de octubre de 2026' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /^Mes del informe:/ }))
    await userEvent.click(screen.getByRole('button', { name: 'diciembre de 2026' }))
    expect(await screen.findByRole('heading', { level: 2, name: 'Informe de diciembre de 2026' })).toBeInTheDocument()
    expect(screen.getByText(/Mes incompleto/)).toHaveTextContent('10/12/2026')
  })
})

describe('el informe por correo', () => {
  const GET = 'GET /companies/c1/report-subscription'
  const PUT = 'PUT /companies/c1/report-subscription'

  it('cada uno se apunta y se borra', async () => {
    const fetch = fakeFetch({
      [GET]: () => json(200, { available: true, frequency: null, email: 'olga@example.com' }),
      [PUT]: (call) => json(200, { available: true, frequency: (call.json as { frequency: string }).frequency, email: 'olga@example.com' }),
    })
    renderWithApi(<ReportMailCard company={company} />, fetch)

    await userEvent.click(await screen.findByRole('button', { name: 'Cada semana' }))
    await waitFor(() => expect(callsTo(fetch, PUT)[0].json).toEqual({ frequency: 'weekly' }))
    expect(await screen.findByRole('status')).toHaveTextContent('olga@example.com')
  })

  it('sin correo configurado no se ofrece', async () => {
    const fetch = fakeFetch({ [GET]: () => json(200, { available: false, frequency: null, email: 'a@b.c' }) })
    const { container } = renderWithApi(<ReportMailCard company={company} />, fetch)
    await waitFor(() => expect(callsTo(fetch, GET)).toHaveLength(1))
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(container).toBeEmptyDOMElement()
  })

  it('el enlace del correo pide confirmar antes de borrar', async () => {
    const fetch = fakeFetch({
      'POST /report-unsubscribe/info': () => json(200, { company: 'Tienda Sol', frequency: 'weekly' }),
      'POST /report-unsubscribe': () => new Response(null, { status: 204 }),
    })
    renderWithApi(<UnsubscribePage />, fetch, { route: '/baja-informe#abc' })

    const confirm = await screen.findByRole('button', { name: 'Dejar de recibirlo' })
    expect(screen.getByText(/Tienda Sol/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /report-unsubscribe')).toHaveLength(0)
    await userEvent.click(confirm)

    expect(await screen.findByRole('status')).toHaveTextContent('Ya no recibirás')
    expect(callsTo(fetch, 'POST /report-unsubscribe')[0].json).toEqual({ token: 'abc' })
  })
})
