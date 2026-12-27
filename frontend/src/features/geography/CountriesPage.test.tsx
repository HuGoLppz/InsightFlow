/** Pantalla «Países»: ventas por país y su evolución (InsightFlow.md §7.3, D36). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, later, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { CountriesPage } from './CountriesPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const coverage = { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }

const country = (key: string, code: string | null, label: string | null, net: string, share: string | null,
                 orders: number | null, customers: number) =>
  ({ key, country_code: code, country_label: label, net_sales: net, share_pct: share, orders, customers })

const GBP = {
  currency: 'GBP', net_sales: '9787012.66',
  countries: [
    country('GB', 'GB', null, '8296689.30', '84.8', 16646, 3920),
    country('IE', 'IE', null, '259228.95', '2.6', 288, 3),
    country('label:Channel Islands', null, 'Channel Islands', '19950.54', '0.2', null, 9),
    country('none', null, null, '120.00', '0.0', 1, 0),
  ],
}

function countriesFor(call: Call, blocks: unknown[] = [GBP]) {
  return json(200, {
    timezone: 'Europe/Madrid',
    date_from: call.url.searchParams.get('date_from'), date_to: call.url.searchParams.get('date_to'),
    by_currency: blocks,
    definitions: { net_sales: 'Ventas + anulaciones + devoluciones + descuentos (D1).' },
  })
}

function evolutionFor(call: Call) {
  const p = call.url.searchParams
  return json(200, {
    currency: p.get('currency'), country: p.get('country'), granularity: p.get('granularity'),
    points: [{ period_start: '2011-11-01', net_sales: p.get('country') === 'IE' ? '1234.50' : '999.00' }],
  })
}

function routes(extra: Record<string, (call: Call) => Response | Promise<Response>> = {}) {
  return {
    'GET /companies/c1/indicators/coverage': () => json(200, coverage),
    'GET /companies/c1/countries': (call: Call) => countriesFor(call),
    'GET /companies/c1/countries/evolution': evolutionFor,
    ...extra,
  }
}

const table = () => screen.findByRole('table', { name: /Países con ventas en GBP/ })

describe('pantalla de países', () => {
  it('abre con los 12 meses que terminan en la última venta y lista los países de más a menos ventas', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CountriesPage company={company} />, fetch)

    const rows = within(await table()).getAllByRole('row').slice(1)
    const asked = callsTo(fetch, 'GET /companies/c1/countries')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to')]).toEqual(['2010-12-10', '2011-12-09'])
    expect(rows.map((r) => within(r).getAllByRole('cell')[0].textContent)).toEqual([
      expect.stringContaining('Reino Unido'), expect.stringContaining('Irlanda'),
      expect.stringContaining('Channel Islands'), expect.stringContaining('Sin país'),
    ])
    const ireland = plain(rows[1].textContent)
    expect(ireland).toContain('259.228,95')
    expect(ireland).toContain('2,6 %')
    expect(ireland).toContain('288')
    expect(plain(rows[2].textContent)).toContain('sin código ISO')
    expect(plain(rows[2].textContent)).toContain('—')          // Pedidos sin dato.
  })

  it('enseña la evolución del primer país y cambia al elegir otro', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<CountriesPage company={company} />, fetch)

    expect(await screen.findByRole('heading', { name: 'Evolución de las ventas netas: Reino Unido' }))
      .toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Ver la evolución de Irlanda' }))

    expect(await screen.findByRole('heading', { name: 'Evolución de las ventas netas: Irlanda' }))
      .toBeInTheDocument()
    const last = callsTo(fetch, 'GET /companies/c1/countries/evolution').at(-1)!.url.searchParams
    expect([last.get('country'), last.get('currency')]).toEqual(['IE', 'GBP'])
    expect(screen.getByRole('button', { name: 'Ver la evolución de Irlanda' }))
      .toHaveAttribute('aria-pressed', 'true')
  })

  it('mientras llega el país elegido no enseña las ventas del anterior', async () => {
    const answer = later()
    renderWithApi(<CountriesPage company={company} />, fakeFetch(routes({
      'GET /companies/c1/countries/evolution': (call) => (
        call.url.searchParams.get('country') === 'IE' ? answer.wait(() => evolutionFor(call)) : evolutionFor(call)),
    })))
    await screen.findByRole('cell', { name: /999,00/ })

    await userEvent.click(screen.getByRole('button', { name: 'Ver la evolución de Irlanda' }))

    const chart = screen.getByRole('region', { name: 'Evolución de las ventas netas: Irlanda' })
    expect(within(chart).queryByText(/999,00/)).not.toBeInTheDocument()
    expect(within(chart).getByText('Cargando…')).toBeInTheDocument()
    answer.arrive()
    expect(await within(chart).findByRole('cell', { name: /1\.234,50/ })).toBeInTheDocument()
  })

  it('enlaza con los productos de cada país', async () => {
    renderWithApi(<CountriesPage company={company} />, fetchWith())

    const rows = within(await table()).getAllByRole('row').slice(1)
    expect(within(rows[2]).getByRole('link', { name: 'Productos de Channel Islands' }))
      .toHaveAttribute('href', '/empresas/c1/productos?pais=label%3AChannel+Islands')
  })

  it('separa las monedas y avisa de que no se suman (D24)', async () => {
    const EUR = { currency: 'EUR', net_sales: '10.00', countries: [country('FR', 'FR', null, '10.00', '100.0', 1, 1)] }
    renderWithApi(<CountriesPage company={company} />,
                  fetchWith({ 'GET /companies/c1/countries': (call) => countriesFor(call, [EUR, GBP]) }))

    expect(await screen.findByRole('table', { name: /Países con ventas en EUR/ })).toBeInTheDocument()
    expect(await table()).toBeInTheDocument()
    expect(screen.getByText(/ventas en 2 monedas/)).toBeInTheDocument()
  })

  it('dice que no hay ventas en el periodo', async () => {
    renderWithApi(<CountriesPage company={company} />,
                  fetchWith({ 'GET /companies/c1/countries': (call) => countriesFor(call, []) }))

    expect(await screen.findByText('No hay ventas confirmadas en este periodo.')).toBeInTheDocument()
  })

  it('sin ventas confirmadas, invita a importar', async () => {
    renderWithApi(<CountriesPage company={company} />, fetchWith({
      'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
    }))

    expect(await screen.findByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeInTheDocument()
  })
})

function fetchWith(extra: Record<string, (call: Call) => Response | Promise<Response>> = {}) {
  return fakeFetch(routes(extra))
}

describe('ventas por región (D56)', () => {
  const region = (country_key: string, name: string | null, net: string, orders: number | null) => ({
    country_key, country_code: country_key, country_label: null, key: name ? `label:${name.toLowerCase()}` : 'none',
    region: name, net_sales: net, share_pct: '25.0', orders, customers: 2 })
  const regionsFor = (items: unknown[]) => (call: Call) => json(200, {
    timezone: 'Europe/Madrid', date_from: call.url.searchParams.get('date_from'),
    date_to: call.url.searchParams.get('date_to'),
    by_currency: [{ currency: 'EUR', net_sales: '100.00', regions: items }],
    definitions: { region: 'La región que trae el archivo, dentro de su país.' } })
  const regionEvolution = (call: Call) => json(200, {
    currency: 'EUR', country: call.url.searchParams.get('country'), region: call.url.searchParams.get('region'),
    granularity: 'month', points: [{ period_start: '2011-11-01', net_sales: '5.00' }] })

  it('distingue la misma región de dos países y pide la evolución con las dos claves', async () => {
    const fetch = fetchWith({
      'GET /companies/c1/regions': regionsFor([region('ES', 'Córdoba', '70.00', 3), region('AR', 'Córdoba', '20.00', null),
                                               region('ES', null, '10.00', 1)]),
      'GET /companies/c1/regions/evolution': regionEvolution,
    })
    renderWithApi(<CountriesPage company={company} />, fetch)
    await table()

    await userEvent.click(screen.getByRole('button', { name: 'Regiones' }))

    const rows = within(await screen.findByRole('table', { name: /Regiones con ventas en EUR/ })).getAllByRole('row').slice(1)
    expect(rows.map((r) => plain(r.textContent))).toEqual([
      expect.stringMatching(/^CórdobaEspaña70,00/), expect.stringMatching(/^CórdobaArgentina20,00.*—/),
      expect.stringMatching(/^Sin regiónEspaña10,00/)])
    await userEvent.click(screen.getByRole('button', { name: 'Ver la evolución de Córdoba (Argentina)' }))

    expect(await screen.findByRole('heading', { name: 'Evolución de las ventas netas: Córdoba (Argentina)' }))
      .toBeInTheDocument()
    const asked = callsTo(fetch, 'GET /companies/c1/regions/evolution').at(-1)!.url.searchParams
    expect([asked.get('country'), asked.get('region')]).toEqual(['AR', 'label:córdoba'])
  })

  it('mientras llega la región elegida no enseña las ventas de la anterior', async () => {
    const answer = later()
    renderWithApi(<CountriesPage company={company} />, fetchWith({
      'GET /companies/c1/regions': regionsFor([region('ES', 'Córdoba', '70.00', 3), region('AR', 'Córdoba', '20.00', 1)]),
      'GET /companies/c1/regions/evolution': (call) => (
        call.url.searchParams.get('country') === 'AR' ? answer.wait(() => regionEvolution(call)) : regionEvolution(call)),
    }))
    await table()
    await userEvent.click(screen.getByRole('button', { name: 'Regiones' }))
    const before = await screen.findByRole('region', { name: 'Evolución de las ventas netas: Córdoba (España)' })
    await within(before).findByRole('cell', { name: /5,00/ })

    await userEvent.click(screen.getByRole('button', { name: 'Ver la evolución de Córdoba (Argentina)' }))

    const chart = screen.getByRole('region', { name: 'Evolución de las ventas netas: Córdoba (Argentina)' })
    expect(within(chart).queryByText(/5,00/)).not.toBeInTheDocument()
    answer.arrive()
    expect(await within(chart).findByRole('cell', { name: /5,00/ })).toBeInTheDocument()
  })

  it('si ninguna venta trae región, dice cómo tenerla', async () => {
    renderWithApi(<CountriesPage company={company} />, fetchWith({
      'GET /companies/c1/regions': regionsFor([region('ES', null, '100.00', 1)]),
    }), { route: '/?ver=regiones' })

    expect(await screen.findByText(/no traen región/)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('ordena los países por cualquier columna (T55)', async () => {
    renderWithApi(<CountriesPage company={company} />, fakeFetch(routes()))
    const header = await screen.findByRole('columnheader', { name: 'Clientes' })
    const table = header.closest('table')!
    const first = () => within(table).getAllByRole('row')[1].textContent

    await userEvent.click(within(header).getByRole('button'))
    const desc = first()
    await userEvent.click(within(header).getByRole('button'))

    expect(header).toHaveAttribute('aria-sort', 'ascending')
    expect(first()).not.toBe(desc)
  })
})

describe('en otros idiomas', () => {
  it.each(['en', 'fr'] as const)('en %s no queda nada en español', async (language) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = renderWithApi(<CountriesPage company={company} />, fakeFetch(routes()))
      await settled(container)
      expect(leftovers(container, [company.name, 'Ventas + anulaciones + devoluciones + descuentos (D1).'])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })
})
