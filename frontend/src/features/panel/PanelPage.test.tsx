/** Tarea 4.4: panel general (InsightFlow.md §7.1, D24, D26 y D27). */

import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, later, type Call } from '../../test/fakeApi'
import { batch, company, countriesFor, regionsFor, summary } from '../../test/fixtures'
import '../../test/charts'
import { todayRoutes } from '../../test/today'
import { renderWithApi } from '../../test/render'
import { chooseComparison, choosePeriod, openComparison, openPeriod } from '../../test/filters'
import { PanelPage } from './PanelPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const coverage = { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }

const ok = (value: string | number) => ({ value, available: true, reason: null })
const missing = (reason: string) => ({ value: null, available: false, reason })

const definitions = {
  net_sales: 'Ventas + anulaciones + devoluciones + descuentos (D1).',
  orders: 'Documentos distintos con al menos una línea de venta.',
  units: 'Unidades vendidas menos las anuladas y las devueltas.',
  average_order_value: 'Ventas netas entre pedidos.',
  comparison: 'El periodo inmediatamente anterior, de la misma duración.',
  change: '(actual − anterior) / anterior × 100.',
}

function gbp(net: string, orders: number, units: string, average: string) {
  return { currency: 'GBP', net_sales: ok(net), orders: ok(orders), units: ok(units),
           average_order_value: ok(average) }
}

/** Una respuesta de /indicators para el periodo pedido, con comparación. */
function summaryFor(call: Call, overrides: Record<string, unknown> = {}) {
  const from = call.url.searchParams.get('date_from')!
  const to = call.url.searchParams.get('date_to')!
  return json(200, {
    timezone: 'Europe/Madrid',
    current: { date_from: from, date_to: to, by_currency: [gbp('9787012.66', 19776, '5318951', '494.89')] },
    previous: { date_from: '2011-10-11', date_to: '2011-11-09', by_currency: [gbp('100', 1, '1', '100')] },
    comparison_unavailable_reason: null,
    changes: [{
      currency: 'GBP', net_sales: ok('12.345'), orders: ok('-4'), units: ok('0'),
      average_order_value: missing('el periodo anterior es 0: no se puede calcular un porcentaje'),
    }],
    definitions,
    ...overrides,
  })
}

/** Ventas netas por periodo: una serie en GBP con un punto por inicio de periodo. */
function evolutionFor(call: Call, points: [string, string][] = [['2011-11-10', '100']]) {
  return json(200, {
    granularity: call.url.searchParams.get('granularity'),
    definition: 'Ventas netas por día, semana (de lunes a domingo) o mes.',
    series: [{ currency: 'GBP', points: points.map(([period_start, net_sales]) => ({ period_start, net_sales })) }],
  })
}

const noBatches = () => json(200, { items: [], next_cursor: null })

function whyData(split: Record<string, string> | null = {
  orders: '-900.00', average_order: '-300.00', outside_orders: '0.00' }, change = '-1200.00') {
  const figures = (net: string, orders: number) =>
    ({ net_sales: net, orders, average_order: '100.00', outside_orders: '0.00' })
  const list = {
    up: [], rest: '-200.00',
    down: [{ key: 'A', name: 'Taza azul', country_code: null, change: '-1000.00' }],
  }
  return {
    date_from: '2011-11-10', date_to: '2011-12-09', previous_from: '2011-10-11',
    previous_to: '2011-11-09', reason: null, length_warning: null,
    definitions: { split: 'Ventas netas = pedidos × importe medio.' },
    by_currency: [{
      currency: 'GBP', current: figures('8800.00', 88), previous: figures('10000.00', 100), change,
      split, split_reason: split ? null : 'No hay pedidos en el periodo elegido.',
      products: list, categories: null, stores: null,
      countries: { up: [], down: [{ key: 'FR', name: null, country_code: 'FR', change: '-1200.00' }],
                   rest: '0.00' },
    }],
  }
}

function panelRoutes(overrides: Record<string, unknown> = {}, extra: Record<string, (call: Call) => Response | Promise<Response>> = {}) {
  return {
    'GET /companies/c1/indicators/coverage': () => json(200, coverage),
    'GET /companies/c1/indicators': (call: Call) => summaryFor(call, overrides),
    'GET /companies/c1/indicators/evolution': (call: Call) => evolutionFor(call),
    'GET /companies/c1/indicators/why': () => json(200, whyData()),
    'GET /companies/c1/indicators/forecast': () => json(200, { by_currency: [], definitions: {} }),
    'GET /companies/c1/imports': noBatches,
    'GET /companies/c1/countries': countriesFor,
    'GET /companies/c1/regions': regionsFor,
    ...todayRoutes,
    ...extra,
  }
}

function Address() {
  return <output aria-label="dirección">{useLocation().search}</output>
}

const tile = (name: string) => screen.getByRole('group', { name })

describe('panel general', () => {
  it('abre con el mes de la última venta, frente a los mismos días del año anterior (D125)', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Ventas netas' })
    const asked = callsTo(fetch, 'GET /companies/c1/indicators')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to'), asked.get('compare')]).toEqual(['2011-12-01', '2011-12-09', 'year'])
    expect(screen.getByRole('button', { name: 'Frente al año anterior' })).toBeInTheDocument()
    expect(within(await openPeriod()).getByRole('button', { name: 'Este mes' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('muestra los cuatro indicadores de cada moneda, con su formato', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Ventas netas' })
    expect(screen.getByRole('heading', { level: 2, name: /GBP/ })).toBeInTheDocument()
    expect(plain(tile('Ventas netas').textContent)).toContain('9.787.012,66 GBP')
    expect(plain(tile('Pedidos').textContent)).toContain('19.776')
    expect(plain(tile('Unidades vendidas').textContent)).toContain('5.318.951')
    expect(plain(tile('Importe medio por pedido').textContent)).toContain('494,89 GBP')
  })

  it('muestra la variación con signo frente al periodo anterior (D26)', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Ventas netas' })
    expect(plain(within(tile('Ventas netas')).getByText(/%/).textContent)).toContain('+12,3 %')
    expect(plain(within(tile('Pedidos')).getByText(/%/).textContent)).toContain('-4,0 %')
    expect(plain(within(tile('Unidades vendidas')).getByText(/%/).textContent)).toContain('0,0 %')
    expect(within(tile('Ventas netas')).getByText(/sube/i)).toBeInTheDocument()
    expect(within(tile('Pedidos')).getByText(/baja/i)).toBeInTheDocument()
    expect(within(tile('Importe medio por pedido')).getByText(/el periodo anterior es 0/)).toBeInTheDocument()
    expect(screen.getByText(/11\/10\/2011 – 09\/11\/2011/)).toBeInTheDocument()
  })

  it('explica en una frase por qué han cambiado las ventas, y en qué (D108)', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)

    const card = await screen.findByRole('region', { name: 'Por qué han cambiado las ventas' })
    expect(plain(card.textContent)).toContain('Has vendido 1.200 GBP menos: hubo menos pedidos y cada uno fue más pequeño.')
    const [orders, average] = within(card).getAllByRole('listitem').map((item) => plain(item.textContent))
    expect(orders).toBe('Menos pedidos-900 GBP88 frente a 100')
    expect(average).toBe('Cada pedido, más pequeño-300 GBP100,00 GBP frente a 100,00 GBP, antes de devoluciones')
    // D129: no es el mismo importe medio que el de las cifras.
    expect(within(card).getByRole('row', { name: /^Importe medio antes de devoluciones/ })).toBeInTheDocument()
    const products = within(card).getByRole('table', { name: 'Productos que más suman y restan' })
    expect(plain(within(products).getByRole('row', { name: /El resto/ }).textContent)).toContain('-200,00')
    expect(within(card).getByRole('row', { name: /Francia/ })).toBeInTheDocument()
    expect(within(card).queryByRole('table', { name: /Tiendas/ })).not.toBeInTheDocument()
    const asked = callsTo(fetch, 'GET /companies/c1/indicators/why')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('compare')]).toEqual(['2011-12-01', 'year'])
  })

  it('si los motivos se contradicen, cada importe dice con su signo si suma o resta (D108)', async () => {
    renderWithApi(<PanelPage company={company} />, fakeFetch(panelRoutes({}, {
      'GET /companies/c1/indicators/why': () => json(200, whyData(
        { orders: '300.00', average_order: '-200.00', outside_orders: '0.00' }, '100.00')),
    })))
    const card = await screen.findByRole('region', { name: 'Por qué han cambiado las ventas' })
    expect(plain(card.textContent)).toContain('Has vendido 100 GBP más: hubo más pedidos y cada uno fue más pequeño.')
    const [orders, average] = within(card).getAllByRole('listitem').map((item) => plain(item.textContent))
    expect(orders).toContain('Más pedidos+300 GBP')
    expect(average).toContain('Cada pedido, más pequeño-200 GBP')
  })

  it('si no se puede repartir, dice por qué; y sin comparación no lo pide (D108)', async () => {
    const { unmount } = renderWithApi(<PanelPage company={company} />, fakeFetch(panelRoutes({}, {
      'GET /companies/c1/indicators/why': () => json(200, whyData(null)),
    })))
    expect(await screen.findByText('No hay pedidos en el periodo elegido.')).toBeInTheDocument()
    unmount()

    const fetch = fakeFetch(panelRoutes({ previous: null, changes: null,
                                          comparison_unavailable_reason: 'faltan datos' }))
    renderWithApi(<PanelPage company={company} />, fetch)
    await screen.findByRole('group', { name: 'Ventas netas' })
    expect(callsTo(fetch, 'GET /companies/c1/indicators/why')).toHaveLength(0)
  })

  it('se puede cambiar con qué se compara, y la elección va en la dirección (D74, D130)', async () => {
    const fetch = fakeFetch(panelRoutes())
    const compared = () => callsTo(fetch, 'GET /companies/c1/indicators').map((c) => c.url.searchParams.get('compare'))
    const { unmount } = renderWithApi(<><PanelPage company={company} /><Address /></>, fetch, { route: '/?pais=ES' })
    await screen.findByRole('group', { name: 'Ventas netas' })

    await chooseComparison('Periodo anterior')

    await waitFor(() => expect(compared()).toEqual(['year', null]))
    expect(screen.getByRole('status', { name: 'dirección' })).toHaveTextContent('?pais=ES&comparar=anterior')
    await chooseComparison('Mismo periodo del año anterior')
    expect(screen.getByRole('status', { name: 'dirección' })).toHaveTextContent('?pais=ES&comparar=anual')
    unmount()

    const again = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, again, { route: '/?comparar=anterior' })
    expect(await screen.findByRole('button', { name: 'Frente al periodo anterior' })).toBeInTheDocument()
    await waitFor(() => expect(callsTo(again, 'GET /companies/c1/indicators')[0].url.searchParams.get('compare')).toBeNull())
  })

  it('se puede no comparar: ni variaciones ni «Por qué» (D130)', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch, { route: '/?comparar=nada' })
    await screen.findByRole('group', { name: 'Ventas netas' })
    expect(screen.getByRole('button', { name: 'Sin comparar' })).toBeInTheDocument()
    expect(within(tile('Ventas netas')).queryByText(/%/)).not.toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/indicators/why')).toHaveLength(0)
  })

  it('se puede comparar con otras fechas, y van en la dirección (D86)', async () => {
    const fetch = fakeFetch(panelRoutes())
    const last = () => callsTo(fetch, 'GET /companies/c1/indicators').at(-1)!.url.searchParams
    renderWithApi(<><PanelPage company={company} /><Address /></>, fetch)
    await screen.findByRole('group', { name: 'Ventas netas' })

    // Empieza por las fechas con las que ya se comparaba.
    await chooseComparison('Otras fechas')
    expect(screen.getByRole('status', { name: 'dirección' }))
      .toHaveTextContent('?comparar=fechas&comparar_desde=2010-12-01&comparar_hasta=2010-12-09')
    await waitFor(() => expect(last().get('compare')).toBe('custom'))
    expect([last().get('compare_from'), last().get('compare_to')]).toEqual(['2010-12-01', '2010-12-09'])

    fireEvent.change(screen.getByLabelText('Comparar desde'), { target: { value: '2011-02-01' } })
    fireEvent.change(screen.getByLabelText('Comparar hasta'), { target: { value: '2011-02-28' } })
    await userEvent.click(screen.getByRole('button', { name: 'Comparar' }))

    await waitFor(() => expect(last().get('compare_from')).toBe('2011-02-01'))
    expect(screen.getByRole('status', { name: 'dirección' })).toHaveTextContent('comparar_hasta=2011-02-28')
    expect(screen.getByRole('button', { name: /^Frente a 1\s*[–-]\s*28 de febrero/ })).toBeInTheDocument()
    await chooseComparison('Nada')
    expect(screen.getByRole('status', { name: 'dirección' })).toHaveTextContent(/^\?comparar=nada$/)
  })

  it('avisa si los dos periodos no duran lo mismo (D86)', async () => {
    const warning = 'Los dos periodos no duran lo mismo: 30 días frente a 28.'
    const fetch = fakeFetch(panelRoutes({ length_warning: warning }))
    renderWithApi(<PanelPage company={company} />, fetch,
                  { route: '/?comparar=fechas&comparar_desde=2011-02-01&comparar_hasta=2011-02-28' })

    expect(await screen.findByText(warning)).toBeInTheDocument()
    expect(within(await openComparison()).getByRole('button', { name: 'Otras fechas', pressed: true })).toBeInTheDocument()
    expect(screen.getByLabelText('Comparar desde')).toHaveValue('2011-02-01')
  })

  it('un indicador no disponible da el motivo en vez de un número', async () => {
    const fetch = fakeFetch(panelRoutes({
      current: { date_from: '2011-11-10', date_to: '2011-12-09', by_currency: [{
        ...gbp('100', 0, '1', '0'),
        orders: missing('3 ventas no tienen número de documento'),
      }] },
    }))
    renderWithApi(<PanelPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Pedidos' })
    expect(within(tile('Pedidos')).getByText('No disponible')).toBeInTheDocument()
    expect(within(tile('Pedidos')).getByText(/3 ventas no tienen número de documento/)).toBeInTheDocument()
  })

  it('explica por qué no hay comparación', async () => {
    const fetch = fakeFetch(panelRoutes({
      previous: null, changes: null,
      comparison_unavailable_reason: 'los datos empiezan el 01/12/2010: no cubren el periodo anterior',
    }))
    renderWithApi(<PanelPage company={company} />, fetch)

    expect(await screen.findByText(/los datos empiezan el 01\/12\/2010/)).toBeInTheDocument()
    expect(within(tile('Ventas netas')).queryByText(/%/)).not.toBeInTheDocument()
  })

  it('cada indicador explica cómo se calcula', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Ventas netas' })
    expect(within(tile('Ventas netas')).getByText(definitions.net_sales)).toBeInTheDocument()
  })

  it('con varias monedas, un bloque por moneda y nunca sumadas (D24)', async () => {
    const eur = { ...gbp('500', 5, '9', '100'), currency: 'EUR' }
    const fetch = fakeFetch(panelRoutes({
      current: { date_from: '2011-11-10', date_to: '2011-12-09', by_currency: [eur, gbp('9787012.66', 19776, '5318951', '494.89')] },
      changes: null, previous: null, comparison_unavailable_reason: 'sin datos',
    }))
    renderWithApi(<PanelPage company={company} />, fetch)

    const eurBlock = await screen.findByRole('region', { name: /EUR/ })
    const gbpBlock = screen.getByRole('region', { name: /GBP/ })
    expect(plain(within(eurBlock).getByRole('group', { name: 'Ventas netas' }).textContent)).toContain('500,00 €')
    expect(plain(within(gbpBlock).getByRole('group', { name: 'Ventas netas' }).textContent)).toContain('9.787.012,66 GBP')
  })
})

describe('periodo', () => {
  it('los atajos piden su periodo', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)
    await screen.findByRole('group', { name: 'Ventas netas' })

    await choosePeriod('Todo')
    await screen.findByText(/01\/12\/2010 – 09\/12\/2011/)
    await choosePeriod('Últimos 3 meses')
    await screen.findByText(/10\/09\/2011 – 09\/12\/2011/)

    const asked = callsTo(fetch, 'GET /companies/c1/indicators').map((c) =>
      `${c.url.searchParams.get('date_from')}/${c.url.searchParams.get('date_to')}`)
    expect(asked).toEqual(['2011-12-01/2011-12-09', '2010-12-01/2011-12-09', '2011-09-10/2011-12-09'])
    const menu = within(await openPeriod())
    expect(menu.getByRole('button', { name: 'Últimos 3 meses' })).toHaveAttribute('aria-pressed', 'true')
    expect(menu.getByRole('button', { name: 'Todo' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('acepta un periodo a medida', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)
    await screen.findByRole('group', { name: 'Ventas netas' })

    await openPeriod()
    await userEvent.clear(screen.getByLabelText('Desde'))
    await userEvent.type(screen.getByLabelText('Desde'), '2011-01-01')
    await userEvent.clear(screen.getByLabelText('Hasta'))
    await userEvent.type(screen.getByLabelText('Hasta'), '2011-06-30')
    await userEvent.click(screen.getByRole('button', { name: 'Ver periodo' }))

    await screen.findByText(/01\/01\/2011 – 30\/06\/2011/)
    expect(callsTo(fetch, 'GET /companies/c1/indicators').at(-1)!.url.search)
      // De hace un año no hay ventas: se compara con el periodo anterior (D130).
      .toBe('?date_from=2011-01-01&date_to=2011-06-30')
    expect(within(await openPeriod()).queryByRole('button', { pressed: true })).not.toBeInTheDocument()
  })

  it('sin ventas confirmadas no pide indicadores e invita a importar', async () => {
    const fetch = fakeFetch({
      'GET /companies/c1/indicators/coverage': () =>
        json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
      'GET /companies/c1/imports': () => json(200, { items: [], next_cursor: null }),
    })
    renderWithApi(<PanelPage company={company} />, fetch)

    expect(await screen.findByText(/Aún no hay ventas confirmadas/)).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'Importar un archivo' })).toHaveAttribute('href', '/empresas/c1/datos/importar')
    expect(callsTo(fetch, 'GET /companies/c1/indicators')).toHaveLength(0)
  })

  it('muestra el error de la API', async () => {
    const fetch = fakeFetch(panelRoutes({}, {
      'GET /companies/c1/indicators': () => json(422, { detail: 'la zona horaria tenía un desfase raro' }),
    }))
    renderWithApi(<PanelPage company={company} />, fetch)

    expect(await screen.findByRole('alert')).toHaveTextContent('desfase raro')
  })
})

const asked = (fetch: ReturnType<typeof fakeFetch>) =>
  callsTo(fetch, 'GET /companies/c1/indicators/evolution').map((c) => c.url.searchParams.get('granularity'))

describe('evolución de las ventas netas (tarea 4.5, T30)', () => {
  it('agrupa según la duración del periodo: día, semana o mes', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)
    await screen.findByRole('region', { name: /Evolución de las ventas netas/ })

    await choosePeriod('Últimos 3 meses')
    await screen.findByText(/10\/09\/2011 – 09\/12\/2011/)
    await choosePeriod('Todo')
    await screen.findByText(/01\/12\/2010 – 09\/12\/2011/)

    expect(asked(fetch)).toEqual(['day', 'week', 'month'])
    const first = callsTo(fetch, 'GET /companies/c1/indicators/evolution')[0].url.searchParams
    expect([first.get('date_from'), first.get('date_to')]).toEqual(['2011-12-01', '2011-12-09'])
  })

  it('el selector cambia la agrupación, y otro periodo vuelve a la automática', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)
    const chart = await screen.findByRole('region', { name: /Evolución de las ventas netas/ })

    expect(within(chart).getByRole('button', { name: 'Día' })).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(within(chart).getByRole('button', { name: 'Mes' }))
    await waitFor(() => expect(asked(fetch).at(-1)).toBe('month'))
    expect(within(chart).getByRole('button', { name: 'Mes' })).toHaveAttribute('aria-pressed', 'true')

    await choosePeriod('Últimos 3 meses')
    await waitFor(() => expect(asked(fetch).at(-1)).toBe('week'))
  })

  it('mientras llega otra agrupación, los datos que se ven siguen con la suya', async () => {
    const answer = later()
    renderWithApi(<PanelPage company={company} />, fakeFetch(panelRoutes({}, {
      'GET /companies/c1/indicators/evolution': (call) => (call.url.searchParams.get('granularity') === 'month'
        ? answer.wait(() => evolutionFor(call, [['2011-11-01', '700']]))
        : evolutionFor(call, [['2011-11-10', '80']])),
    })))
    const chart = await screen.findByRole('region', { name: /Evolución de las ventas netas/ })
    await within(chart).findByRole('row', { name: /^10\/11\/2011 80,00/ })

    await userEvent.click(within(chart).getByRole('button', { name: 'Mes' }))

    expect(within(chart).getByRole('button', { name: 'Mes' })).toHaveAttribute('aria-pressed', 'true')
    expect(within(chart).getByRole('row', { name: /^10\/11\/2011 80,00/ })).toBeInTheDocument()
    answer.arrive()
    expect(await within(chart).findByRole('row', { name: /^noviembre de 2011 \(incompleto\) 700,00/ })).toBeInTheDocument()
  })

  it('da los datos en una tabla y marca los periodos incompletos', async () => {
    const fetch = fakeFetch(panelRoutes({}, {
      'GET /companies/c1/indicators/evolution': (call) => evolutionFor(call,
        [['2011-11-01', '1500.5'], ['2011-12-01', '-20']]),
    }))
    renderWithApi(<PanelPage company={company} />, fetch)
    const chart = await screen.findByRole('region', { name: /Evolución de las ventas netas/ })
    await userEvent.click(within(chart).getByRole('button', { name: 'Mes' }))

    await userEvent.click(await within(chart).findByText('Ver los datos en una tabla'))
    const table = within(chart).getByRole('table', { name: /Ventas netas por periodo/ })
    expect(await within(table).findByRole('row', { name: /noviembre de 2011 \(incompleto\) 1\.500,50\sGBP/ })).toBeInTheDocument()
    expect(within(table).getByRole('row', { name: /diciembre de 2011 \(incompleto\) -20,00\sGBP/ })).toBeInTheDocument()
    expect(within(chart).getByText(/periodos incompletos/)).toBeInTheDocument()
  })

  it('un periodo completo no se marca', async () => {
    const fetch = fakeFetch(panelRoutes({}, {
      'GET /companies/c1/indicators/evolution': (call) => evolutionFor(call, [['2011-11-10', '80']]),
    }))
    renderWithApi(<PanelPage company={company} />, fetch)
    const chart = await screen.findByRole('region', { name: /Evolución de las ventas netas/ })

    await userEvent.click(await within(chart).findByText('Ver los datos en una tabla'))
    const table = within(chart).getByRole('table', { name: /Ventas netas por periodo/ })
    expect(within(table).getByRole('row', { name: /^10\/11\/2011 80,00\sGBP$/ })).toBeInTheDocument()
    expect(within(chart).queryByText(/periodos incompletos/)).not.toBeInTheDocument()
  })

  it('muestra el error de la API en el gráfico', async () => {
    const fetch = fakeFetch(panelRoutes({}, {
      'GET /companies/c1/indicators/evolution': () => json(422, { detail: 'el periodo tiene más de 1000 puntos' }),
    }))
    renderWithApi(<PanelPage company={company} />, fetch)
    const chart = await screen.findByRole('region', { name: /Evolución de las ventas netas/ })

    expect(await within(chart).findByRole('alert')).toHaveTextContent('más de 1000 puntos')
  })
})

describe('de dónde salen los datos (tarea 4.6, T31)', () => {
  const outside = summary({ first_transaction: '2009-01-01T10:00:00+00:00', last_transaction: '2009-02-01T10:00:00+00:00' })

  it('lista las cargas confirmadas con datos en el periodo, con sus avisos', async () => {
    const fetch = fakeFetch(panelRoutes({}, {
      'GET /companies/c1/imports': () => json(200, { items: [
        batch('confirmed', { id: 'b1', source_filename: 'ventas.csv', confirmed_at: '2026-12-17T11:00:00+00:00' }),
        batch('confirmed', { id: 'b2', source_filename: 'antiguo.csv', summary: outside }),
        batch('discarded', { id: 'b3', source_filename: 'descartado.csv' }),
      ], next_cursor: null }),
    }))
    renderWithApi(<PanelPage company={company} />, fetch)

    const block = await screen.findByRole('region', { name: 'De dónde salen estos datos' })
    const item = await within(block).findByRole('listitem')
    expect(within(item).getByRole('link', { name: 'ventas.csv' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b1')
    expect(item).toHaveTextContent('Confirmada el 17/12/2026')
    expect(item).toHaveTextContent('datos del 01/12/2010 al 09/12/2011')
    expect(item).toHaveTextContent('1.200 filas importadas')
    expect(item).toHaveTextContent('7 líneas sin cliente')
    expect(item).toHaveTextContent('5 posibles duplicados')
    expect(item).not.toHaveTextContent('anulaciones')               // 0: no se menciona
    expect(within(block).queryByText('antiguo.csv')).not.toBeInTheDocument()
    expect(within(block).queryByText('descartado.csv')).not.toBeInTheDocument()
  })

  it('pide todas las páginas del historial', async () => {
    const fetch = fakeFetch(panelRoutes({}, {
      'GET /companies/c1/imports': (call) => json(200, call.url.searchParams.get('cursor')
        ? { items: [batch('confirmed', { id: 'b7', source_filename: 'segunda.csv' })], next_cursor: null }
        : { items: [], next_cursor: 'k1' }),
    }))
    renderWithApi(<PanelPage company={company} />, fetch)

    const block = await screen.findByRole('region', { name: 'De dónde salen estos datos' })
    expect(await within(block).findByRole('link', { name: 'segunda.csv' })).toBeInTheDocument()
  })

  it('recuerda que las cargas pendientes de revisar no cuentan', async () => {
    const fetch = fakeFetch(panelRoutes({}, {
      'GET /companies/c1/imports': () => json(200, { items: [
        batch('confirmed'), batch('pending_review', { id: 'b2' }), batch('pending_review', { id: 'b3' }),
      ], next_cursor: null }),
    }))
    renderWithApi(<PanelPage company={company} />, fetch)

    const block = await screen.findByRole('region', { name: 'De dónde salen estos datos' })
    expect(await within(block).findByText(/2 cargas pendientes de revisar/)).toBeInTheDocument()
    expect(within(block).getByRole('link', { name: 'Ver las cargas' })).toHaveAttribute('href', '/empresas/c1/datos/cargas')
  })
})

describe('en otros idiomas', () => {
  it.each(['en', 'fr'] as const)('en %s no queda nada en español', async (language) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = renderWithApi(<PanelPage company={company} />, fakeFetch(panelRoutes()))
      await settled(container, '.kpi-grid')
      expect(leftovers(container, [company.name, 'Ventas + anulaciones + devoluciones + descuentos (D1).', 'Documentos distintos con al menos una línea de venta.', 'Unidades vendidas menos las anuladas y las devueltas.', 'Unidades vendidas', 'el periodo anterior es 0: no se puede calcular un porcentaje', 'Ventas netas entre pedidos.', 'Ventas netas = pedidos × importe medio.', 'Lo que más se vende.', 'Cálido es más; frío, menos.', 'Sumadas desde el primer día.', 'Ventas netas por día, semana (de lunes a domingo) o mes.'])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })
})
