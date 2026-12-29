import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { PlaceFilter } from '../geography/PlaceFilter'
import { OriginsPage } from './OriginsPage'
import { fakeFetch, json, callsTo } from '../../test/fakeApi'
import { renderWithApi } from '../../test/render'
import { company as COMPANY } from '../../test/fixtures'
import '../../test/charts'

const BASE = `/companies/${COMPANY.id}`
const MARGIN = { available: true, cost: '48', margin: '32', margin_pct: '40.0', coverage_pct: '100', reason: null }

function api(dimensions: unknown[]) {
  return fakeFetch({
    [`GET ${BASE}/indicators/coverage`]: () =>
      json(200, { timezone: 'Europe/Madrid', first_day: '2026-03-01', last_day: '2026-03-31' }),
    [`GET ${BASE}/origins/values`]: () => json(200, { dimensions }),
    [`GET ${BASE}/origins`]: ({ url }) => json(200, {
      timezone: 'Europe/Madrid', date_from: '2026-03-01', date_to: '2026-03-31',
      dimension: url.searchParams.get('dimension'),
      by_currency: [{
        currency: 'EUR', net_sales: '100.00', margin: MARGIN,
        origins: [
          { ...(url.searchParams.get('dimension') === 'brand' ? { key: 'label:arena', name: 'Arena' }
            : { key: 'label:centro', name: 'Centro' }), net_sales: '75.00', share_pct: '75.0', orders: 1, units: '2',
            average_order_value: '75.00', customers: 1, margin: MARGIN },
          { key: 'none', name: null, net_sales: '25.00', share_pct: '25.0', orders: 1, units: '2',
            average_order_value: '25.00', customers: 1, margin: MARGIN },
        ],
      }],
      definitions: { origin: 'Cómo se agrupa.' },
    }),
    [`GET ${BASE}/indicators/evolution`]: () => json(200, { granularity: 'day', definition: '', series: [] }),
  })
}

const BRANDS = { dimension: 'brand', values: [{ key: 'label:arena', name: 'Arena' }] }
const STORES = [{ dimension: 'store', values: [{ key: 'label:centro', name: 'Centro' }, { key: 'none', name: null }] }]

describe('Tiendas, marcas y pagos (D80 y D105)', () => {
  it('lista cada tienda, también las ventas sin ella, y enlaza con el filtro puesto', async () => {
    const fetch = api(STORES)
    renderWithApi(<OriginsPage company={COMPANY} />, fetch)

    const table = await screen.findByRole('table', { name: /Ventas por tienda en EUR/ })
    expect(within(table).getByRole('link', { name: 'Sin tienda' })).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Centro' })).getByRole('link', { name: 'Productos de Centro' }))
      .toHaveAttribute('href', `/empresas/${COMPANY.id}/productos?tienda=label%3Acentro`)

    await userEvent.click(within(table).getByRole('link', { name: 'Sin tienda' }))
    await within(await screen.findByRole('region', { name: 'Sin tienda' })).findByRole('heading', { name: 'Evolución de las ventas netas' })
    expect(callsTo(fetch, `GET ${BASE}/indicators/evolution`).at(-1)!.url.searchParams.get('store'))
      .toBe('none')
  })

  it('sin ninguno de los datos explica cómo añadirlos', async () => {
    renderWithApi(<OriginsPage company={COMPANY} />, api([]))

    expect(await screen.findByRole('heading', { name: /no traen tienda, vendedor, marca/ })).toBeInTheDocument()
  })

  it('compara las marcas, con las ventas sin marca aparte y el filtro en los enlaces (D105)', async () => {
    const fetch = api([...STORES, BRANDS])
    renderWithApi(<OriginsPage company={COMPANY} />, fetch, { route: '/empresas/c1/ventas/tiendas?ver=marca' })

    const table = await screen.findByRole('table', { name: /Ventas por marca en EUR/ })
    expect(callsTo(fetch, `GET ${BASE}/origins`).at(-1)!.url.searchParams.get('dimension')).toBe('brand')
    expect(within(table).getByRole('link', { name: 'Sin marca' })).toBeInTheDocument()
    expect(within(screen.getByRole('region', { name: 'Arena' })).getByRole('link', { name: 'Productos de Arena' }))
      .toHaveAttribute('href', `/empresas/${COMPANY.id}/productos?marca=label%3Aarena`)
  })

  it('compara las formas de pago (D106)', async () => {
    const fetch = api([...STORES, BRANDS, { dimension: 'payment_method', values: [{ key: 'none', name: null }] }])
    renderWithApi(<OriginsPage company={COMPANY} />, fetch)

    await userEvent.click(await screen.findByRole('button', { name: 'Formas de pago' }))

    const table = await screen.findByRole('table', { name: /Ventas por forma de pago en EUR/ })
    expect(callsTo(fetch, `GET ${BASE}/origins`).at(-1)!.url.searchParams.get('dimension')).toBe('payment_method')
    await userEvent.click(within(table).getByRole('link', { name: 'Sin forma de pago' }))
    await within(await screen.findByRole('region', { name: 'Sin forma de pago' })).findByRole('heading', { name: 'Evolución de las ventas netas' })
    expect(callsTo(fetch, `GET ${BASE}/indicators/evolution`).at(-1)!.url.searchParams.get('payment_method'))
      .toBe('none')
  })
})

describe('filtro por tienda, canal y vendedor (D80)', () => {
  it('solo sale lo que tiene datos, y elegirlo conserva el país', async () => {
    const chosen: unknown[] = []
    const fetch = fakeFetch({
      [`GET ${BASE}/origins/values`]: () => json(200, { dimensions: STORES }),
      [`GET ${BASE}/countries`]: () => json(200, { by_currency: [] }),
      [`GET ${BASE}/regions`]: () => json(200, { by_currency: [] }),
    })
    renderWithApi(<PlaceFilter company={COMPANY} period={{ from: '2026-03-01', to: '2026-03-31' }}
                               value={{ country: 'ES' }} onChange={(place) => chosen.push(place)} />, fetch)

    await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Tienda' }), 'Sin tienda')

    expect(chosen).toEqual([{ country: 'ES', store: 'none' }])
    expect(screen.queryByRole('combobox', { name: 'Canal' })).not.toBeInTheDocument()
  })
})
