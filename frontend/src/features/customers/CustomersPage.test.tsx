/** Tarea 5.5: pantalla «Clientes» con el RFM y los segmentos (D28, D29, D31 y D32). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, later, type Call } from '../../test/fakeApi'
import { company, countriesFor, regionsFor } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { choosePeriod, openPeriod } from '../../test/filters'
import { CustomersPage } from './CustomersPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const coverage = { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }

const scores = (counts: number[], ranges: [string, string][]) =>
  counts.map((customers, i) => ({ score: i + 1, customers, min: ranges[i][0], max: ranges[i][1] }))

function rfmBlock(overrides: Record<string, unknown> = {}) {
  return {
    currency: 'GBP', available: true, reason: null, customers: 4245,
    net_sales_with_customer_pct: '85.0', lines_with_customer_pct: '75.9', coverage_warning: null,
    coverage_note: null, excluded_without_sale: 24, excluded_without_positive_value: 17,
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
    number, name: NAMES[number - 1], customers, share, net_sales: '1000.00', net_sales_share: netShare, silhouette,
    recency: spread(recency, '0', '364'), frequency: spread(orders, '1', '206'),
    monetary: spread(value, '0.01', '278571.62'),
  }
}

const NAMES = ['Compran una vez y gastan menos', 'Compran una vez y han comprado hace poco', 'Compran una vez y gastan más', 'Compran a menudo y gastan más']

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

const tenureGroup = (customers: number, share: string, net: string, netShare: string | null) =>
  ({ customers, share_pct: share, net_sales: net, net_sales_share_pct: netShare })

function newReturningBlock(overrides: Record<string, unknown> = {}) {
  return {
    currency: 'GBP', history_from: '2010-12-01', history_days: 9, short_history: true,
    new: tenureGroup(3763, '88.3', '5199351.78', '65.1'), returning: tenureGroup(499, '11.7', '2781909.27', '34.9'),
    ...overrides,
  }
}

function newReturningFor(call: Call, blocks = [newReturningBlock()]) {
  return json(200, {
    timezone: 'Europe/Madrid',
    date_from: call.url.searchParams.get('date_from'), date_to: call.url.searchParams.get('date_to'),
    by_currency: blocks,
    definitions: { new: 'Nuevo: su primera venta en esta moneda es del periodo (D37).' },
  })
}

function newReturningEvolution(call: Call) {
  const p = call.url.searchParams
  return json(200, {
    currency: p.get('currency'), granularity: p.get('granularity'),
    points: [{ period_start: '2011-11-01', new_customers: 324, returning_customers: 1337 }],
  })
}

const band = (min: number, max: number | null, customers: number, share: string, netShare: string) =>
  ({ min, max, customers, share_pct: share, net_sales: '1000.00', net_sales_share_pct: netShare })

function distributionFor(call: Call, overrides: Record<string, unknown> = {}) {
  return json(200, {
    currency: call.url.searchParams.get('currency'), available: true, reason: null, customers: 4245,
    value: Array.from({ length: 10 }, (_, i) => ({
      number: i + 1, customers: i < 5 ? 425 : 424, min: '3500.10', max: '278571.62', net_sales: '4865000.50',
      net_sales_share_pct: i === 0 ? '61.0' : '4.3', cumulative_share_pct: i === 1 ? '65.4' : '61.0' })),
    value_reason: null,
    orders: [band(1, 1, 1499, '35.3', '8.0'), band(4, 5, 480, '11.3', '9.1'), band(21, null, 0, '0.0', '0.0')],
    recency: [band(0, 30, 1650, '38.9', '70.2'), band(366, null, 0, '0.0', '0.0')],
    definitions: { value: 'Los clientes en 10 grupos (D50).' },
    ...overrides,
  })
}

const lapsingCustomer = (ref: string, overrides: Record<string, unknown> = {}) => ({
  customer_ref: ref, purchase_days: 7, usual_interval_days: '24.5', last_purchase: '2011-09-01',
  days_without: 99, net_sales: '5400.10', ...overrides,
})

function lapsingPage(overrides: Record<string, unknown> = {}) {
  return {
    last_day: '2011-12-09', total: 21, items: [lapsingCustomer('12400')], next_cursor: null,
    definitions: { lapsing: 'Clientes que han comprado en 3 días distintos o más (D76).' }, ...overrides,
  }
}

const cohort = (month: string, customers: number, months: (string | null)[], overrides = {}) => ({
  month, customers, complete: true, short_history: false,
  months: months.map((share_pct) => ({ customers: 3, share_pct, complete: true })), ...overrides,
})

function retentionData(overrides: Record<string, unknown> = {}) {
  return {
    last_day: '2011-12-09', history_from: '2010-12-01',
    cohorts: [
      cohort('2011-01-01', 1417, ['20.0', '40.0'], { short_history: true }),
      cohort('2011-02-01', 9, [null]),
      cohort('2011-03-01', 12, [], { complete: false }),
    ],
    definitions: { cohort: 'Cada fila reúne a los clientes de un mes (D77).' }, ...overrides,
  }
}

function spendData() {
  const spend = (average: string | null, reason: string | null = null) =>
    [3, 6, 12].map((months) => ({ months, average: months === 12 ? null : average,
                                   reason: months === 12 ? 'incomplete' : reason }))
  return {
    last_day: '2011-12-09', history_from: '2010-12-01',
    summary: [
      { months: 3, average: '150.00', customers: 1417, cohorts: 1, short_history: false },
      { months: 6, average: '412.00', customers: 1417, cohorts: 1, short_history: false },
      { months: 12, average: null, customers: 0, cohorts: 0, short_history: false },
    ],
    cohorts: [
      { month: '2011-01-01', customers: 1417, short_history: false, spend: spend('412.00') },
      { month: '2011-02-01', customers: 9, short_history: false, spend: spend(null, 'small') },
    ],
    definitions: { window: 'En 3 meses es el mes de la primera compra y los 2 siguientes.' },
  }
}

function secondData(overrides: Record<string, unknown> = {}) {
  return {
    last_day: '2011-12-09', history_from: '2010-12-01', short_history: false, customers: 200,
    returned: 80, median_days: '45.5', average_pct: '30.0',
    horizons: [
      { days: 30, customers: 190, returned: 38, share_pct: '20.0' },
      { days: 60, customers: 180, returned: 54, share_pct: '30.0' },
      { days: 90, customers: 9, returned: 3, share_pct: null },
      { days: 365, customers: 0, returned: 0, share_pct: null },
    ],
    distribution: [{ from_days: 1, to_days: 30, customers: 38, share_pct: '47.5' },
                   { from_days: 366, to_days: null, customers: 0, share_pct: '0.0' }],
    first_products: [{ product_ref: 'A', product_name: 'Taza azul', customers: 40, returned: 20, share_pct: '50.0' }],
    second_products: [{ product_ref: 'S', product_name: 'Vela', customers: 12, share_pct: '15.0' }],
    definitions: { cause: 'Que vayan juntos no quiere decir que el producto sea la causa.' },
    ...overrides,
  }
}

function decliningPage(overrides: Record<string, unknown> = {}) {
  return {
    date_from: '2011-09-10', date_to: '2011-12-09', previous_from: '2010-09-10', previous_to: '2010-12-09',
    unavailable_reason: null, total: 1, next_cursor: null, definitions: { change: 'Ahora menos hace un año.' },
    items: [{ customer_ref: '13000', net_sales: '600.00', previous: '1000.00', change: '-400.00',
              change_pct: '-40.0', last_purchase: '2011-12-01' }], ...overrides,
  }
}

function droppedPage(overrides: Record<string, unknown> = {}) {
  return {
    last_day: '2011-12-09', total: 1, next_cursor: null, definitions: { reason: 'No se sabe por qué lo dejó.' },
    items: [{ customer_ref: '13000', product_ref: '22423', product_name: 'Vela', purchase_days: 5,
              usual_interval_days: '20', last_purchase: '2011-10-01', days_without: 69, net_sales: '80.00' }],
    ...overrides,
  }
}

function routes(extra: Record<string, (call: Call) => Response | Promise<Response>> = {}) {
  return {
    'GET /companies/c1/indicators/coverage': () => json(200, coverage),
    'GET /companies/c1/new-customers': (call: Call) => newReturningFor(call),
    'GET /companies/c1/new-customers/evolution': newReturningEvolution,
    'GET /companies/c1/rfm': (call: Call) => rfmFor(call),
    'GET /companies/c1/rfm/distribution': (call: Call) => distributionFor(call),
    'GET /companies/c1/segments': (call: Call) => segmentsFor(call),
    'GET /companies/c1/customers/lapsing': () => json(200, lapsingPage()),
    'GET /companies/c1/customers/declining': () => json(200, decliningPage()),
    'GET /companies/c1/customers/dropped-products': () => json(200, droppedPage()),
    'GET /companies/c1/cohorts': () => json(200, retentionData()),
    'GET /companies/c1/cohorts/spend': () => json(200, spendData()),
    'GET /companies/c1/cohorts/second-purchase': () => json(200, secondData()),
    'GET /companies/c1/segments/customers': () => json(200, {
      items: [customer('12347', 4), customer('12348', 3)], next_cursor: null }),
    'GET /companies/c1/countries': countriesFor,
    'GET /companies/c1/regions': regionsFor,
    ...extra,
  }
}

const groupButton = (n: number) => screen.getByRole('button', { name: new RegExp(`^${NAMES[n - 1]}`) })
const firstGroup = () => screen.findByRole('button', { name: new RegExp(`^${NAMES[0]}`) })

describe('pantalla de clientes', () => {
  it('abre con el mes de la última venta (D125)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await firstGroup()
    const asked = callsTo(fetch, 'GET /companies/c1/rfm')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to')]).toEqual(['2011-12-01', '2011-12-09'])
    expect(within(await openPeriod()).getByRole('button', { name: 'Este mes' })).toHaveAttribute('aria-pressed', 'true')
    const segments = callsTo(fetch, 'GET /companies/c1/segments')[0].url.searchParams
    expect([segments.get('currency'), segments.get('date_from')]).toEqual(['GBP', '2011-12-01'])
  })

  it('da la cobertura de los identificadores de cliente (D29)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    const block = await screen.findByRole('region', { name: 'Ventas con cliente identificado' })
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

  it('explica una cobertura que pasa del 100 % (D43)', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/rfm': (call) => rfmFor(call, [rfmBlock({
        net_sales_with_customer_pct: '102.6', net_sales_without_customer: '-30.74',
        coverage_note: 'pasa del 100 % porque las líneas sin cliente restan más de lo que suman' })]),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    const block = await screen.findByRole('region', { name: 'Ventas con cliente identificado' })
    expect(plain(block.textContent)).toContain('102,6 %')
    expect(within(block).getByText(/Pasa del 100 % porque las líneas sin cliente restan/)).toBeInTheDocument()
  })

  it('sin nota si la cobertura no pasa del 100 %', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    const block = await screen.findByRole('region', { name: 'Ventas con cliente identificado' })
    expect(within(block).queryByText(/Pasa del 100 %/)).not.toBeInTheDocument()
  })

  it('describe cada grupo por lo que se ve en él y, al elegirlo, frente a todos (D31, D128)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await firstGroup()
    const top = groupButton(4)
    expect(plain(top.textContent)).toBe('Compran a menudo y gastan más723 clientes64,5 % de las ventas netas')
    const groups = within(screen.getByRole('group', { name: 'Grupo' })).getAllByRole('button')
    expect(groups.map((one) => one.textContent!.match(/^\D+/)![0])).toEqual(['Todos', ...[...NAMES].reverse()])
    expect(screen.queryByText(/Segmento/)).not.toBeInTheDocument()

    await userEvent.click(top)

    const usual = plain((await screen.findByRole('region', { name: 'Compran a menudo y gastan más' })).textContent)
    expect(usual).toContain('17,0 %')
    expect(usual).toContain('3.348,48 GBP')
    expect(usual).toContain('651,47 GBP')        // La mediana de todos, para comparar.
    expect(usual).toContain('7 días')
  })

  it('la calidad del reparto queda en «¿Cómo se calculan los grupos?», plegada (D128)', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()))

    await firstGroup()
    const how = screen.getByText('¿Cómo se calculan los grupos?').closest('details')!
    expect(how).not.toHaveAttribute('open')
    expect(plain(how.textContent)).toContain('0,334')
    expect(plain(how.textContent)).toContain('4. Compran a menudo y gastan más: silueta 0,301')
  })

  it('muestra las limitaciones que da la API', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await firstGroup()
    const limits = screen.getByText('¿Cómo se calculan los grupos?').closest('details')!
    expect(within(limits).getByText('Estructura')).toBeInTheDocument()
    expect(within(limits).getByText(/la estructura es débil/)).toBeInTheDocument()
  })

  it('muestra el reparto de las puntuaciones R, F y M', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    const table = await screen.findByRole('table', { name: /Puntuaciones/, hidden: true })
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

    const table = await screen.findByRole('table', { name: /Puntuaciones/, hidden: true })
    const five = within(table).getAllByRole('row')
      .find((r) => within(r).queryByRole('rowheader', { name: '5' }))!
    expect(plain(five.textContent)).not.toContain('NaN')
    expect(within(five).getAllByRole('cell').map((c) => plain(c.textContent))).toEqual(['0', '0', '0'])
  })

  it('lista los clientes con su grupo, filtra por grupo y pide más páginas', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/segments/customers': (call) => json(200, call.url.searchParams.get('cursor')
        ? { items: [customer('12350', 2)], next_cursor: null }
        : { items: [customer('12347', 2)], next_cursor: 'k1' }),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    const table = await screen.findByRole('table', { name: /Clientes/ })
    await within(table).findByText('12347')
    expect(plain(within(table).getAllByRole('row')[1].textContent)).toContain('3.598,21')
    expect(within(table).getByRole('row', { name: /^12347/ })).toHaveTextContent('Compran una vez y han comprado hace poco')

    await userEvent.click(groupButton(2))
    expect(groupButton(2)).toHaveAttribute('aria-pressed', 'true')
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/segments/customers').at(-1)!
      .url.searchParams.get('segment')).toBe('2'))

    await userEvent.click(await screen.findByRole('button', { name: 'Ver más clientes' }))
    expect(await within(table).findByText('12350')).toBeInTheDocument()
    const last = callsTo(fetch, 'GET /companies/c1/segments/customers').at(-1)!.url.searchParams
    expect([last.get('cursor'), last.get('segment')]).toEqual(['k1', '2'])
  })

  it('el grupo elegido va en la dirección: se abre con él puesto y se quita con «Todos»', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?grupo=3' })

    await firstGroup()
    expect(groupButton(3)).toHaveAttribute('aria-pressed', 'true')
    expect(await screen.findByRole('link', { name: '12347' })).toHaveAttribute('href', expect.stringContaining('grupo=3'))
    const asked = () => callsTo(fetch, 'GET /companies/c1/segments/customers').map((c) => c.url.searchParams.get('segment'))
    expect(asked()).toEqual(['3'])          // Nunca la de todos antes que la suya.

    await userEvent.click(screen.getByRole('button', { name: /^Todos/ }))
    await waitFor(() => expect(asked().at(-1)).toBeNull())
  })

  it('las tres vistas cambian en la misma página, y cada una pide solo lo suyo (D132)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await firstGroup()
    expect(callsTo(fetch, 'GET /companies/c1/customers/lapsing')).toHaveLength(0)
    expect(callsTo(fetch, 'GET /companies/c1/cohorts')).toHaveLength(0)
    await userEvent.click(screen.getByRole('button', { name: 'A recuperar' }))
    expect(await screen.findByRole('region', { name: 'Clientes que se están perdiendo' })).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: /^Clientes en GBP/ })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Comportamiento' }))
    expect(await screen.findByRole('region', { name: 'Cuántos clientes vuelven' })).toBeInTheDocument()
  })

  it.each([['#lapsing-GBP', 'A recuperar'], ['#retention-GBP', 'Comportamiento']])(
    'un enlace a un apartado (%s) abre la vista en la que está', async (hash, view) => {
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()), { route: `/${hash}` })
      expect(await screen.findByRole('button', { name: view, pressed: true })).toBeInTheDocument()
    })

  it('enseña cuántos clientes vuelven, por mes de su primera compra (D77)', async () => {
    const data = retentionData()
    data.cohorts[0].months[1].complete = false
    const fetch = fakeFetch(routes({ 'GET /companies/c1/cohorts': () => json(200, data) }))
    renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=comportamiento&pais=ES' })

    const section = await screen.findByRole('region', { name: 'Cuántos clientes vuelven' })
    const table = await within(section).findByRole('table')
    const texts = within(table).getAllByRole('row').map((r) =>
      [...r.children].map((cell) => plain(cell.textContent)))
    expect(texts).toEqual([
      ['Primera compra', 'Clientes', 'Meses después'], ['1', '2'],
      ['ene 2011 †', '1.417', '20,0 %', '40,0 % *'],
      ['feb 2011', '9', '—', ''],
      ['mar 2011', '12 *', ''],
    ])
    // Más intenso cuantos más vuelven.
    const tint = (text: string) => within(table).getByText((_, el) =>
      el?.tagName === 'TD' && plain(el.textContent) === text).style.getPropertyValue('--tint')
    expect([tint('20,0 %'), tint('40,0 % *'), tint('—')]).toEqual(['25%', '50%', '0%'])
    expect(within(table).getAllByTitle('3 de 1.417 clientes')).toHaveLength(2)
    expect(section).toHaveTextContent('Hay datos desde el 01/12/2010')
    expect(section).toHaveTextContent('* Mes sin terminar: hay datos hasta el 09/12/2011')
    expect(callsTo(fetch, 'GET /companies/c1/cohorts').map((c) => c.url.search))
      .toEqual(['?country=ES&currency=GBP'])
  })

  it.each([
    ['No hay compras con cliente identificado', []],
    ['hacen falta datos de más de un mes', [cohort('2011-12-01', 5, [], { complete: false })]],
  ])('si no se puede saber cuántos vuelven, dice por qué: %s', async (message, cohorts) => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
      'GET /companies/c1/cohorts': () => json(200, retentionData({ cohorts })),
    })), { route: '/?ver=comportamiento' })

    const section = await screen.findByRole('region', { name: 'Cuántos clientes vuelven' })
    expect(await within(section).findByText(new RegExp(message))).toBeInTheDocument()
    expect(within(section).queryByRole('table')).not.toBeInTheDocument()
  })

  it('enseña los clientes que se están perdiendo, con los números que lo explican (D76)', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/customers/lapsing': (call) => json(200, call.url.searchParams.get('cursor')
        ? lapsingPage({ items: [lapsingCustomer('12500', { usual_interval_days: '1' })] })
        : lapsingPage({ next_cursor: 'k1' })),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=recuperar&pais=ES' })

    const section = await screen.findByRole('region', { name: 'Clientes que se están perdiendo' })
    const row = await within(section).findByRole('row', { name: /^12400/ })
    expect(plain(row.textContent)).toBe('12400cada 24,5 días701/09/201199 días5.400,10')
    expect(section).toHaveTextContent('21 clientes compraban con regularidad')
    expect(section).toHaveTextContent('hasta el 09/12/2011')
    expect(within(section).getByRole('link', { name: '12400' })).toHaveAttribute('href',
      expect.stringMatching(/clientes\/ficha\?.*pais=ES&cliente=12400&moneda=GBP$/))
    expect(within(section).getByText(/en 3 días distintos o más/)).toBeInTheDocument()

    await userEvent.click(within(section).getByRole('button', { name: 'Ver más clientes que se están perdiendo' }))
    expect(plain((await within(section).findByRole('row', { name: /^12500/ })).textContent)).toContain('cada día')
    const asked = callsTo(fetch, 'GET /companies/c1/customers/lapsing')
    expect(asked.map((c) => c.url.search)).toEqual([
      '?country=ES&currency=GBP&order=net_sales&direction=desc&limit=10',
      '?country=ES&currency=GBP&order=net_sales&direction=desc&cursor=k1&limit=10'])

    // No depende del periodo: al cambiarlo no se vuelve a pedir.
    await choosePeriod('Últimos 30 días')
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/rfm')).toHaveLength(2))
    expect(callsTo(fetch, 'GET /companies/c1/customers/lapsing')).toHaveLength(2)
  })

  it('si nadie se está perdiendo, lo dice', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
      'GET /companies/c1/customers/lapsing': () => json(200, lapsingPage({ total: 0, items: [] })),
    })), { route: '/?ver=recuperar' })

    const section = await screen.findByRole('region', { name: 'Clientes que se están perdiendo' })
    expect(await within(section).findByText(/Ningún cliente cumple la regla/)).toBeInTheDocument()
    expect(within(section).queryByRole('table')).not.toBeInTheDocument()
  })

  it('enseña quién compra menos que hace un año y qué ha dejado de pedir cada uno (D121)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=recuperar&pais=ES' })

    const less = await screen.findByRole('region', { name: 'Clientes que compran menos' })
    const row = await within(less).findByRole('row', { name: /^13000/ })
    expect(plain(row.textContent)).toMatch(/01\/12\/2011.*1\.000,00.*600,00.*40,0.*Baja−400,00/)
    expect(less).toHaveTextContent('10/09/2011 – 09/12/2011, comparado con 10/09/2010 – 09/12/2010')
    expect(callsTo(fetch, 'GET /companies/c1/customers/declining')[0].url.search)
      .toBe('?country=ES&currency=GBP&order=change&direction=asc&limit=10')

    const dropped = screen.getByRole('region', { name: 'Productos que han dejado de pedir' })
    expect(plain((await within(dropped).findByRole('row', { name: /Vela/ })).textContent))
      .toBe('Vela2242313000cada 20 días501/10/201169 días80,00')
    expect(within(dropped).getByRole('link', { name: '13000' })).toHaveAttribute('href', expect.stringMatching(/cliente=13000/))
    expect(within(dropped).getByText('No se sabe por qué lo dejó.')).toBeInTheDocument()
  })

  it('sin datos de hace un año, dice por qué no se sabe quién compra menos', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
      'GET /companies/c1/customers/declining': () => json(200, decliningPage({
        previous_from: null, previous_to: null, unavailable_reason: 'los datos empiezan el 01/12/2010', total: 0, items: [] })),
    })), { route: '/?ver=recuperar' })
    const less = await screen.findByRole('region', { name: 'Clientes que compran menos' })
    expect(await within(less).findByText('Todavía no se puede saber: los datos empiezan el 01/12/2010.')).toBeInTheDocument()
    expect(within(less).queryByRole('table')).not.toBeInTheDocument()
    expect(within(less).queryByText(/Ningún cliente/)).not.toBeInTheDocument()
  })

  it('compara cada cliente con otro periodo, también a quien ya no compra (D120)', async () => {
    const gone = { customer_ref: 'viejo', last_purchase: null, recency_days: null, frequency: 0, monetary: '0',
                   r_score: null, f_score: null, m_score: null, segment: null,
                   compared: { previous: '50.00', change: '-50.00', change_pct: '-100' } }
    const fetch = fakeFetch(routes({
      'GET /companies/c1/segments/customers': () => json(200, { items: [gone], next_cursor: null, comparison: {
        date_from: '2010-01-01', date_to: '2010-12-31', unavailable_reason: null, length_warning: null } }),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?comparar=anual&orden=change' })
    const row = await screen.findByRole('row', { name: /^viejo/ })
    expect(plain(row.textContent)).toMatch(/^viejo———00,0050,00Baja−50,00.*100,0.*$/)
    const asked = callsTo(fetch, 'GET /companies/c1/segments/customers')[0].url.searchParams
    expect([asked.get('compare'), asked.get('order'), asked.get('direction')]).toEqual(['year', 'change', 'asc'])
  })

  it('un periodo relativo va a la ficha tal cual, sin pasar a fechas fijas (D125)', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()), { route: '/?periodo=last3m&pais=GB' })
    expect(await screen.findByRole('link', { name: '12347' })).toHaveAttribute('href',
      '/empresas/c1/clientes/ficha?periodo=last3m&pais=GB&cliente=12347&moneda=GBP')
  })

  it('cada cliente enlaza con su ficha, con el periodo de la lista (D73)', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()),
                  { route: '/?desde=2011-01-01&hasta=2011-06-30' })

    // El periodo de la dirección es el de la lista: así se vuelve de una ficha.
    expect(await screen.findByRole('link', { name: '12347' })).toHaveAttribute('href',
      '/empresas/c1/clientes/ficha?desde=2011-01-01&hasta=2011-06-30&cliente=12347&moneda=GBP')
  })

  it('abre la lista por ventas netas y deja cambiar el orden (D52)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    expect(await screen.findByRole('table', { name: 'Clientes en GBP, de más a menos ventas netas' })).toBeInTheDocument()
    const asked = () => callsTo(fetch, 'GET /companies/c1/segments/customers').at(-1)!.url.searchParams.get('order')
    expect(asked()).toBe('net_sales')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Ordenar por: clientes en GBP' }), 'Pedidos')

    expect(await screen.findByRole('table', { name: 'Clientes en GBP, de más a menos pedidos' })).toBeInTheDocument()
    await waitFor(() => expect(asked()).toBe('orders'))
  })

  it('el gasto de un cliente sigue el filtro por tienda (D80)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=comportamiento&tienda=centro' })

    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/cohorts/spend')).not.toHaveLength(0))
    expect(callsTo(fetch, 'GET /companies/c1/cohorts/spend').at(-1)!.url.searchParams.get('store')).toBe('centro')
  })

  it('enseña cuántos vuelven, cuánto tardan y qué compran (D100)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=comportamiento&periodo=last12m' })

    const section = (await screen.findAllByRole('region', { name: 'De la primera a la segunda compra' }))[0]
    const totals = await within(section).findByRole('list', { name: /que vuelven/ })
    const [month, , few, never] = within(totals).getAllByRole('listitem').map((li) => li.textContent)
    expect(month).toContain('38 de 190 clientes')
    expect(few).toContain('hacen falta 10')
    expect(never).toContain('Aún no se sabe')
    expect(within(section).getByText('45,5 días')).toBeInTheDocument()
    expect(within(section).getByRole('row', { name: /Taza azul/ })).toHaveTextContent('50')
    expect(within(section).getByRole('row', { name: /Vela/ })).toHaveTextContent('12')
    const asked = callsTo(fetch, 'GET /companies/c1/cohorts/second-purchase')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to')]).toEqual(['2010-12-10', '2011-12-09'])
  })

  it('si nadie compró por primera vez en el periodo, lo dice (D100)', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
      'GET /companies/c1/cohorts/second-purchase': () => json(200, secondData({ customers: 0 })),
    })), { route: '/?ver=comportamiento' })
    expect(await screen.findAllByText('Nadie hizo su primera compra en este periodo.')).not.toHaveLength(0)
  })

  it('enseña cuánto gasta un cliente nuevo y qué grupos aún no se pueden medir (D85)', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()), { route: '/?ver=comportamiento' })

    const section = (await screen.findAllByRole('region', { name: 'Cuánto gasta un cliente con el tiempo' }))[0]
    expect(await within(section).findByText(/en sus primeros 6 meses/)).toHaveTextContent(/412,00/)
    const table = within(section).getByRole('table')
    expect(within(table).getByRole('row', { name: /feb.* 2011|feb.* 11/i })).toHaveTextContent('Menos de 10 clientes')
    expect(within(table).getByRole('row', { name: /ene.* 2011|ene.* 11/i })).toHaveTextContent('Aún no se sabe')
  })

  describe('distribución de valor y actividad (D50 y D51)', () => {
    const cells = (table: HTMLElement, header: string) =>
      within(within(table).getByRole('rowheader', { name: header }).closest('tr')!)
        .getAllByRole('cell').map((c) => plain(c.textContent))

    it('reparte el valor en 10 grupos y dice cuánto reúne el primero', async () => {
      const fetch = fakeFetch(routes())
      renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=comportamiento&periodo=last12m' })

      const table = await screen.findByRole('table', { name: /^Valor: clientes en 10 grupos/ })
      expect(cells(table, '1')).toEqual(['425', '3.500,10 – 278.571,62', '4.865.000,50', '61,0 %', '61,0 %'])
      expect(cells(table, '2').at(-1)).toBe('65,4 %')
      const section = screen.getByRole('region', { name: 'Distribución de valor y actividad' })
      expect(plain(section.textContent)).toContain('Los 425 clientes con más ventas netas reúnen el 61,0 % del total')
      const asked = callsTo(fetch, 'GET /companies/c1/rfm/distribution')[0].url.searchParams
      expect([asked.get('currency'), asked.get('date_from'), asked.get('date_to')])
        .toEqual(['GBP', '2010-12-10', '2011-12-09'])
    })

    it('reparte los clientes por pedidos y por días desde la última compra', async () => {
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()), { route: '/?ver=comportamiento' })

      const orders = await screen.findByRole('table', { name: 'Actividad: pedidos en el periodo' })
      expect(cells(orders, '1 pedido')).toEqual(['1.499', '35,3 %', '8,0 %'])
      expect(cells(orders, '4 – 5 pedidos')[0]).toBe('480')
      expect(cells(orders, 'Más de 20 pedidos')[0]).toBe('0')
      const recency = screen.getByRole('table', { name: 'Actividad: días desde la última compra' })
      expect(cells(recency, '0 – 30 días')).toEqual(['1.650', '38,9 %', '70,2 %'])
      expect(cells(recency, 'Más de 365 días')[0]).toBe('0')
    })

    it('con pocos clientes da el motivo y mantiene la actividad', async () => {
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
        'GET /companies/c1/rfm/distribution': (call) => distributionFor(call, {
          value: [], value_reason: 'hacen falta al menos 10 clientes para repartirlos en 10 grupos' }),
      })), { route: '/?ver=comportamiento' })

      expect(await screen.findByText(/No hay reparto por valor: hacen falta al menos 10 clientes/)).toBeInTheDocument()
      expect(screen.queryByRole('table', { name: /^Valor/ })).not.toBeInTheDocument()
      expect(screen.getByRole('table', { name: 'Actividad: pedidos en el periodo' })).toBeInTheDocument()
    })
  })

  it('sin grupos da el motivo y sigue mostrando las puntuaciones y los clientes', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/segments': (call) => segmentsFor(call, {
        available: false, reason: 'hacen falta al menos 5 clientes para formar 4 grupos; en el periodo hay 3',
        k: null, customers: null, silhouette: null, stability: null, overall: null, groups: [], limitations: [] }),
      'GET /companies/c1/segments/customers': () => json(200, {
        items: [customer('12347', null)], next_cursor: null }),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)

    expect(await screen.findByText(/hacen falta al menos 5 clientes/)).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Grupo' })).not.toBeInTheDocument()
    expect(screen.queryByRole('columnheader', { name: 'Grupo' })).not.toBeInTheDocument()
    expect(await screen.findByRole('table', { name: /Puntuaciones/, hidden: true })).toBeInTheDocument()
    expect(await screen.findByText('12347')).toBeInTheDocument()
  })

  it('el grupo elegido deja de filtrar donde no hay grupos', async () => {
    const without = { available: false, reason: 'hacen falta al menos 5 clientes para formar 4 grupos; en el periodo hay 3',
                      k: null, customers: null, silhouette: null, stability: null, overall: null, groups: [],
                      limitations: [] }
    const recent = (call: Call) => call.url.searchParams.get('date_from') === '2011-09-10'
    const fetch = fakeFetch(routes({
      'GET /companies/c1/segments': (call) => segmentsFor(call, recent(call) ? without : {}),
      'GET /companies/c1/segments/customers': (call) => json(200, {
        items: recent(call) && call.url.searchParams.get('segment') ? [] : [customer('12347', recent(call) ? null : 3)],
        next_cursor: null }),
    }))
    renderWithApi(<CustomersPage company={company} />, fetch)
    await firstGroup()
    await userEvent.click(groupButton(3))
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/segments/customers').at(-1)!
      .url.searchParams.get('segment')).toBe('3'))

    await choosePeriod('Últimos 3 meses')

    await screen.findByText(/hacen falta al menos 5 clientes/)
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/segments/customers').at(-1)!
      .url.searchParams.get('segment')).toBeNull())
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
    expect(callsTo(fetch, 'GET /companies/c1/rfm/distribution')).toHaveLength(0)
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

  it.each([
    ['comportamiento', ['Nuevos y recurrentes', 'Segunda compra', 'Cuántos vuelven', 'Cuánto gastan', 'Distribución']],
    ['recuperar', ['Se están perdiendo', 'Compran menos', 'Han dejado de pedir']],
  ])('en la vista «%s», un índice lleva a cada apartado de la moneda (T51)', async (view, labels) => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()), { route: `/?ver=${view}` })

    const index = await screen.findByRole('navigation', { name: 'Apartados de clientes en GBP' })
    await waitFor(() => expect(within(index).getAllByRole('link').map((a) => a.textContent)).toEqual(labels))
    // Cada enlace lleva a un título que existe.
    for (const link of within(index).getAllByRole('link')) {
      expect(document.getElementById(link.getAttribute('href')!.slice(1))?.tagName).toBe('H3')
    }
  })

  it('sin RFM, el índice solo lleva a lo que hay', async () => {
    renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
      'GET /companies/c1/rfm': (call) => rfmFor(call, [rfmBlock({ available: false, reason: 'faltan clientes' })]),
    })), { route: '/?ver=comportamiento' })

    const index = await screen.findByRole('navigation', { name: 'Apartados de clientes en GBP' })
    expect(within(index).getAllByRole('link').map((a) => a.textContent))
      .toEqual(['Nuevos y recurrentes', 'Segunda compra', 'Cuántos vuelven', 'Cuánto gastan'])
  })

  it('al cambiar de periodo vuelve a pedirlo todo con las fechas nuevas', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CustomersPage company={company} />, fetch)

    await firstGroup()
    await choosePeriod('Últimos 3 meses')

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

  describe('clientes nuevos y recurrentes (D37)', () => {
    const section = () => screen.findByRole('region', { name: 'Clientes nuevos y recurrentes' })

    it('separa los nuevos de los recurrentes, con sus ventas netas', async () => {
      const fetch = fakeFetch(routes())
      renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=comportamiento&periodo=last12m' })

      const nuevos = within(await section()).getByRole('group', { name: 'Nuevos' })
      expect(plain(nuevos.textContent)).toContain('3.763')
      expect(plain(nuevos.textContent)).toContain('88,3 %')
      expect(plain(nuevos.textContent)).toContain('5.199.351,78 GBP')
      expect(plain(nuevos.textContent)).toContain('65,1 %')
      const recurrentes = within(await section()).getByRole('group', { name: 'Recurrentes' })
      expect(plain(recurrentes.textContent)).toContain('499')
      expect(plain(recurrentes.textContent)).toContain('2.781.909,27 GBP')
      const asked = callsTo(fetch, 'GET /companies/c1/new-customers')[0].url.searchParams
      expect([asked.get('date_from'), asked.get('date_to')]).toEqual(['2010-12-10', '2011-12-09'])
    })

    it('dice desde cuándo hay datos y avisa si hay poca historia', async () => {
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()), { route: '/?ver=comportamiento' })

      const text = plain((await section()).textContent)
      expect(text).toContain('Hay ventas confirmadas en GBP desde el 01/12/2010')
      expect(text).toContain('Antes del periodo solo hay 9 días de historia')
    })

    it('si los datos empiezan dentro del periodo, lo dice así', async () => {
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
        'GET /companies/c1/new-customers': (call) => newReturningFor(call, [newReturningBlock({
          history_from: '2011-01-04', history_days: 0 })]),
      })), { route: '/?ver=comportamiento' })

      const text = plain((await section()).textContent)
      expect(text).toContain('Los datos empiezan el 04/01/2011, dentro del periodo')
      expect(text).not.toContain('0 días')
    })

    it('sin aviso si hay historia suficiente', async () => {
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
        'GET /companies/c1/new-customers': (call) => newReturningFor(call, [newReturningBlock({
          history_days: 182, short_history: false })]),
      })), { route: '/?ver=comportamiento' })

      const text = plain((await section()).textContent)
      expect(text).toContain('desde el 01/12/2010')
      expect(text).not.toContain('Antes del periodo solo hay')
    })

    it('enseña la evolución por meses y cambia de agrupación', async () => {
      const fetch = fakeFetch(routes())
      renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=comportamiento&periodo=last12m' })

      const table = await within(await section()).findByRole('table', { name: /Clientes nuevos y recurrentes por periodo/ })
      expect(plain(table.textContent)).toContain('324')
      expect(plain(table.textContent)).toContain('1.337')
      const first = callsTo(fetch, 'GET /companies/c1/new-customers/evolution')[0].url.searchParams
      expect([first.get('currency'), first.get('granularity')]).toEqual(['GBP', 'month'])

      await userEvent.click(within(await section()).getByRole('button', { name: 'Semana' }))

      await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/new-customers/evolution')
        .at(-1)!.url.searchParams.get('granularity')).toBe('week'))
    })

    it('mientras llega otra agrupación, los datos que se ven siguen con la suya', async () => {
      const answer = later()
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
        'GET /companies/c1/new-customers/evolution': (call) => (call.url.searchParams.get('granularity') === 'day'
          ? answer.wait(() => newReturningEvolution(call)) : newReturningEvolution(call)),
      })), { route: '/?ver=comportamiento&periodo=last12m' })
      const table = await within(await section()).findByRole('table', { name: /Clientes nuevos y recurrentes por periodo/ })
      expect(within(table).getByRole('row', { name: /^noviembre de 2011/ })).toBeInTheDocument()

      await userEvent.click(within(await section()).getByRole('button', { name: 'Día' }))

      expect(within(table).getByRole('row', { name: /^noviembre de 2011/ })).toBeInTheDocument()
      answer.arrive()
      expect(await within(table).findByRole('row', { name: /^01\/11\/2011/ })).toBeInTheDocument()
    })

    it('se ve aunque el RFM no esté disponible', async () => {
      renderWithApi(<CustomersPage company={company} />, fakeFetch(routes({
        'GET /companies/c1/rfm': (call) => rfmFor(call, [rfmBlock({ available: false, reason: 'poca cobertura' })]),
      })), { route: '/?ver=comportamiento' })

      expect(await section()).toBeInTheDocument()
    })
  })
})

describe('en otros idiomas', () => {
  it.each((['en', 'fr'] as const).flatMap((language) => ['lista', 'recuperar', 'comportamiento'].map((view) => [language, view] as const)))(
    'en %s, en la vista «%s», no queda nada en español', async (language, view) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = renderWithApi(<CustomersPage company={company} />, fakeFetch(routes()), { route: `/?ver=${view}` })
      await settled(container)
      expect(leftovers(container, [company.name, 'Ahora menos hace un año.', 'No se sabe por qué lo dejó.', 'Que vayan juntos no quiere decir que el producto sea la causa.', 'Cada fila reúne a los clientes de un mes (D77).', 'En 3 meses es el mes de la primera compra y los 2 siguientes.', 'Los grupos describen este periodo.', 'Periodo', 'Clientes que han comprado en 3 días distintos o más (D76).', ...NAMES])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })
})
