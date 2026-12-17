/** Tarea 5.5: pantalla «Clientes» con el RFM y los segmentos (D28, D29, D31 y D32). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { CustomersPage } from './CustomersPage'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const coverage = { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }

const scores = (counts: number[], ranges: [string, string][]) =>
  counts.map((customers, i) => ({ score: i + 1, customers, min: ranges[i][0], max: ranges[i][1] }))

function rfmBlock(overrides: Record<string, unknown> = {}) {
  return {
    currency: 'GBP', available: true, reason: null, customers: 4245,
    net_sales_with_customer_pct: '85.0', lines_with_customer_pct: '75.9', coverage_warning: null,
    excluded_without_sale: 24, excluded_without_positive_value: 17,
    lines_without_customer: 124078, net_sales_without_customer: '1406562.47',
    recency: scores([850, 848, 883, 842, 822], [['240', '364'], ['97', '239'], ['38', '96'], ['13', '37'], ['0', '12']]),
    frequency: scores([1499, 797, 504, 623, 822], [['1', '1'], ['2', '2'], ['3', '3'], ['4', '6'], ['7', '206']]),
    monetary: scores([849, 849, 849, 849, 849], [['0.01', '255.00'], ['255.01', '520.00'], ['520.01', '1000.00'],
                                                 ['1000.01', '2300.00'], ['2300.01', '278571.62']]),
    ...overrides,
  }
}

function rfmFor(call: Call, blocks = [rfmBlock()]) {
  return json(200, {
    timezone: 'Europe/Madrid',
    date_from: call.url.searchParams.get('date_from'), date_to: call.url.searchParams.get('date_to'),
    by_currency: blocks,
    definitions: { recency: 'Días desde la última compra hasta el último día del periodo.' },
  })
}

const spread = (median: string, min: string, max: string) => ({ median, min, max })

function group(number: number, customers: number, share: string, netShare: string,
               recency: string, orders: string, value: string, silhouette: number) {
  return {
    number, customers, share, net_sales: '1000.00', net_sales_share: netShare, silhouette,
    recency: spread(recency, '0', '364'), frequency: spread(orders, '1', '206'),
    monetary: spread(value, '0.01', '278571.62'),
  }
}

function segmentsFor(call: Call, overrides: Record<string, unknown> = {}) {
  return json(200, {
    currency: call.url.searchParams.get('currency'), available: true, reason: null,
    k: 4, customers: 4245, silhouette: 0.334, stability: 0.998,
    overall: { customers: 4245, net_sales: '7976000.00', recency: spread('49', '0', '364'),
               frequency: spread('2', '1', '206'), monetary: spread('651.47', '0.01', '278571.62') },
    groups: [
      group(1, 1531, '36.1', '6.6', '172', '1', '286.79', 0.404),
      group(2, 743, '17.5', '4.0', '18', '2', '375.42', 0.246),
      group(3, 1248, '29.4', '24.9', '50', '4', '1241.27', 0.319),
      group(4, 723, '17.0', '64.5', '7', '9', '3348.48', 0.301),
    ],
    limitations: [
      { title: 'Estructura', text: 'La silueta media es 0,334. Entre 0,25 y 0,50 la estructura es débil.' },
      { title: 'Periodo', text: 'Los grupos describen este periodo.' },
    ],
    definitions: { silhouette: 'De −1 a 1: cuánto más cerca está cada cliente de su grupo.' },
    ...overrides,
  })
}

const customer = (ref: string, segment: number | null) => ({
  customer_ref: ref, last_purchase: '2011-12-07', recency_days: 2, frequency: 6, monetary: '3598.21',
  r_score: 5, f_score: 5, m_score: 5, segment,
})

function routes(extra: Record<string, (call: Call) => Response> = {}) {
  return {
    'GET /companies/c1/indicators/coverage': () => json(200, coverage),
    'GET /companies/c1/rfm': (call: Call) => rfmFor(call),
    'GET /companies/c1/segments': (call: Call) => segmentsFor(call),
    'GET /companies/c1/segments/customers': () => json(200, {
      items: [customer('12347', 4), customer('12348', 3)], next_cursor: null }),
    ...extra,
  }
}

const segmentCard = (n: number) => screen.getByRole('group', { name: `Segmento ${n}` })

describe('pantalla de clientes', () => {
  it('abre con los 12 meses que terminan en la última venta (D28)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Segmento 1' })
    const asked = callsTo(fetch, 'GET /companies/c1/rfm')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to')]).toEqual(['2010-12-10', '2011-12-09'])
    expect(screen.getByRole('button', { name: 'Últimos 12 meses' })).toHaveAttribute('aria-pressed', 'true')
    const segments = callsTo(fetch, 'GET /companies/c1/segments')[0].url.searchParams
    expect([segments.get('currency'), segments.get('date_from')]).toEqual(['GBP', '2010-12-10'])
  })

  it('da la cobertura de los identificadores de cliente (D29)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    const block = await screen.findByRole('region', { name: /Cobertura/ })
    expect(plain(block.textContent)).toContain('85,0 %')
    expect(plain(block.textContent)).toContain('75,9 %')
    expect(plain(block.textContent)).toContain('124.078')
    expect(plain(block.textContent)).toContain('1.406.562,47 GBP')
  })

  it('avisa si la cobertura es baja', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/rfm': (call) => rfmFor(call, [rfmBlock({
        net_sales_with_customer_pct: '76.8', coverage_warning: 'solo el 76,8 % de las ventas netas tiene cliente' })]),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    expect(await screen.findByText(/solo el 76,8 % de las ventas netas/)).toBeInTheDocument()
  })

  it('describe cada segmento frente a todos los clientes (D31)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Segmento 1' })
    expect([1, 2, 3, 4].map((n) => segmentCard(n))).toHaveLength(4)
    const top = plain(segmentCard(4).textContent)
    expect(top).toContain('723')
    expect(top).toContain('17,0 %')
    expect(top).toContain('64,5 %')
    expect(top).toContain('3.348,48 GBP')
    expect(top).toContain('651,47 GBP')        // La mediana de todos, para comparar.
    expect(top).toContain('7 días')
    expect(top).toContain('0,301')
    expect(plain(screen.getByRole('region', { name: /Segmentos/ }).textContent)).toContain('0,334')
  })

  it('muestra las limitaciones que da la API', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    const limits = await screen.findByRole('region', { name: /Cómo leer los segmentos/ })
    expect(within(limits).getByText('Estructura')).toBeInTheDocument()
    expect(within(limits).getByText(/la estructura es débil/)).toBeInTheDocument()
  })

  it('muestra el reparto de las puntuaciones R, F y M', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    const table = await screen.findByRole('table', { name: /Puntuaciones/ })
    const rows = within(table).getAllByRole('row')
    const five = rows.find((r) => within(r).queryByRole('rowheader', { name: '5' }))!
    expect(plain(five.textContent)).toContain('822')       // R y F.
    expect(plain(five.textContent)).toContain('0 – 12 días')
    expect(plain(five.textContent)).toContain('7 – 206')
    expect(plain(five.textContent)).toContain('2.300,01 – 278.571,62')
    const two = rows.find((r) => within(r).queryByRole('rowheader', { name: '2' }))!
    expect(plain(two.textContent)).toContain('· 2 pedidos')           // 2 – 2: un solo valor.
    const one = rows.find((r) => within(r).queryByRole('rowheader', { name: '1' }))!
    expect(plain(one.textContent)).toContain('· 1 pedido')
  })

  it('una puntuación sin clientes no muestra rango (la API lo da vacío)', async () => {
    // Con pocos clientes, alguna puntuación se queda sin ninguno: min y max llegan a null.
    const empty = { score: 5, customers: 0, min: null, max: null }
    const block = rfmBlock({
      recency: [empty, ...rfmBlock().recency.slice(0, 4).map((g, i) => ({ ...g, score: i + 1 }))],
      frequency: [{ ...empty }, ...rfmBlock().frequency.slice(0, 4).map((g, i) => ({ ...g, score: i + 1 }))],
      monetary: [{ ...empty }, ...rfmBlock().monetary.slice(0, 4).map((g, i) => ({ ...g, score: i + 1 }))],
    })
    const fetch = fakeFetch(routes({ 'GET /companies/c1/rfm': (call) => rfmFor(call, [block]) }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    const table = await screen.findByRole('table', { name: /Puntuaciones/ })
    const five = within(table).getAllByRole('row')
      .find((r) => within(r).queryByRole('rowheader', { name: '5' }))!
    expect(plain(five.textContent)).not.toContain('NaN')
    expect(within(five).getAllByRole('cell').map((c) => plain(c.textContent))).toEqual(['0', '0', '0'])
  })

  it('lista los clientes con su segmento, filtra por segmento y pide más páginas', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/segments/customers': (call) => json(200, call.url.searchParams.get('cursor')
        ? { items: [customer('12350', 2)], next_cursor: null }
        : { items: [customer('12347', 2)], next_cursor: 'k1' }),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    const table = await screen.findByRole('table', { name: /Clientes/ })
    await within(table).findByText('12347')
    expect(plain(within(table).getAllByRole('row')[1].textContent)).toContain('3.598,21')

    await userEvent.selectOptions(screen.getByLabelText('Segmento'), '2')
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/segments/customers').at(-1)!
      .url.searchParams.get('segment')).toBe('2'))

    await userEvent.click(await screen.findByRole('button', { name: 'Ver más clientes' }))
    expect(await within(table).findByText('12350')).toBeInTheDocument()
    const last = callsTo(fetch, 'GET /companies/c1/segments/customers').at(-1)!.url.searchParams
    expect([last.get('cursor'), last.get('segment')]).toEqual(['k1', '2'])
  })

  it('sin segmentos da el motivo y sigue mostrando el RFM y los clientes', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/segments': (call) => segmentsFor(call, {
        available: false, reason: 'hacen falta al menos 5 clientes para formar 4 grupos; en el periodo hay 3',
        k: null, customers: null, silhouette: null, stability: null, overall: null, groups: [], limitations: [] }),
      'GET /companies/c1/segments/customers': () => json(200, {
        items: [customer('12347', null)], next_cursor: null }),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    expect(await screen.findByText(/hacen falta al menos 5 clientes/)).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Segmento 1' })).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Segmento')).not.toBeInTheDocument()
    expect(await screen.findByRole('table', { name: /Puntuaciones/ })).toBeInTheDocument()
    expect(await screen.findByText('12347')).toBeInTheDocument()
  })

  it('sin RFM da el motivo y no pide segmentos ni clientes', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/rfm': (call) => rfmFor(call, [rfmBlock({
        available: false, net_sales_with_customer_pct: '40.0',
        reason: 'solo el 40,0 % de las ventas netas tiene cliente identificado; hace falta al menos el 50 %' })]),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    expect(await screen.findByText(/hace falta al menos el 50 %/)).toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/segments')).toHaveLength(0)
    expect(callsTo(fetch, 'GET /companies/c1/segments/customers')).toHaveLength(0)
    expect(screen.queryByRole('table', { name: /Puntuaciones/ })).not.toBeInTheDocument()
  })

  it('cada moneda va en su bloque, con sus propios segmentos (D24)', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/rfm': (call) => rfmFor(call, [rfmBlock(), rfmBlock({ currency: 'EUR' })]),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    expect(await screen.findByRole('heading', { level: 2, name: /Clientes en GBP/ })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 2, name: /Clientes en EUR/ })).toBeInTheDocument()
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/segments')
      .map((c) => c.url.searchParams.get('currency')).sort()).toEqual(['EUR', 'GBP']))
  })

  it('al cambiar de periodo vuelve a pedirlo todo con las fechas nuevas', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Segmento 1' })
    await userEvent.click(screen.getByRole('button', { name: 'Últimos 3 meses' }))

    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/segments').at(-1)!
      .url.searchParams.get('date_from')).toBe('2011-09-10'))
    expect(callsTo(fetch, 'GET /companies/c1/rfm').at(-1)!.url.searchParams.get('date_from')).toBe('2011-09-10')
  })

  it('sin ventas confirmadas explica cómo empezar', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    expect(await screen.findByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/rfm')).toHaveLength(0)
  })
})
