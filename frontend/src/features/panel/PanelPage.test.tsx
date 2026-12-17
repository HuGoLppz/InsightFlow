/** Tarea 4.4: panel general (InsightFlow.md §7.1, D24, D26 y D27). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { PanelPage } from './PanelPage'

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

function panelRoutes(overrides: Record<string, unknown> = {}) {
  return {
    'GET /companies/c1/indicators/coverage': () => json(200, coverage),
    'GET /companies/c1/indicators': (call: Call) => summaryFor(call, overrides),
  }
}

const tile = (name: string) => screen.getByRole('group', { name })

describe('panel general', () => {
  it('abre con los 30 días que terminan en la última venta (D27)', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)

    await screen.findByRole('group', { name: 'Ventas netas' })
    const asked = callsTo(fetch, 'GET /companies/c1/indicators')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to')]).toEqual(['2011-11-10', '2011-12-09'])
    expect(screen.getByRole('button', { name: 'Últimos 30 días' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText(/10\/11\/2011 – 09\/12\/2011/)).toBeInTheDocument()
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
    expect(plain(within(eurBlock).getByRole('group', { name: 'Ventas netas' }).textContent)).toContain('500,00 EUR')
    expect(plain(within(gbpBlock).getByRole('group', { name: 'Ventas netas' }).textContent)).toContain('9.787.012,66 GBP')
  })
})

describe('periodo', () => {
  it('los atajos piden su periodo', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)
    await screen.findByRole('group', { name: 'Ventas netas' })

    await userEvent.click(screen.getByRole('button', { name: 'Todo' }))
    await screen.findByText(/01\/12\/2010 – 09\/12\/2011/)
    await userEvent.click(screen.getByRole('button', { name: 'Últimos 3 meses' }))
    await screen.findByText(/10\/09\/2011 – 09\/12\/2011/)

    const asked = callsTo(fetch, 'GET /companies/c1/indicators').map((c) =>
      `${c.url.searchParams.get('date_from')}/${c.url.searchParams.get('date_to')}`)
    expect(asked).toEqual(['2011-11-10/2011-12-09', '2010-12-01/2011-12-09', '2011-09-10/2011-12-09'])
    expect(screen.getByRole('button', { name: 'Últimos 3 meses' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Todo' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('acepta un periodo a medida', async () => {
    const fetch = fakeFetch(panelRoutes())
    renderWithApi(<PanelPage company={company} />, fetch)
    await screen.findByRole('group', { name: 'Ventas netas' })

    await userEvent.clear(screen.getByLabelText('Desde'))
    await userEvent.type(screen.getByLabelText('Desde'), '2011-01-01')
    await userEvent.clear(screen.getByLabelText('Hasta'))
    await userEvent.type(screen.getByLabelText('Hasta'), '2011-06-30')
    await userEvent.click(screen.getByRole('button', { name: 'Ver periodo' }))

    await screen.findByText(/01\/01\/2011 – 30\/06\/2011/)
    expect(callsTo(fetch, 'GET /companies/c1/indicators').at(-1)!.url.search)
      .toBe('?date_from=2011-01-01&date_to=2011-06-30')
    expect(screen.getByRole('button', { name: 'Últimos 30 días' })).toHaveAttribute('aria-pressed', 'false')
  })

  it('sin ventas confirmadas no pide indicadores e invita a importar', async () => {
    const fetch = fakeFetch({
      'GET /companies/c1/indicators/coverage': () =>
        json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
    })
    renderWithApi(<PanelPage company={company} />, fetch)

    expect(await screen.findByText(/Aún no hay ventas confirmadas/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Importar un archivo' })).toHaveAttribute('href', '/empresas/c1/importar')
    expect(callsTo(fetch, 'GET /companies/c1/indicators')).toHaveLength(0)
  })

  it('muestra el error de la API', async () => {
    const fetch = fakeFetch({
      'GET /companies/c1/indicators/coverage': () => json(200, coverage),
      'GET /companies/c1/indicators': () => json(422, { detail: 'la zona horaria tenía un desfase raro' }),
    })
    renderWithApi(<PanelPage company={company} />, fetch)

    expect(await screen.findByRole('alert')).toHaveTextContent('desfase raro')
  })
})
