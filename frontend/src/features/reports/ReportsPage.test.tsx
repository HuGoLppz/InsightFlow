/** Informes a medida (D99). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import '../../test/charts'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company, otherCompany } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import type { Company } from '../../api/types'
import { lastDayOf } from './ReportChart'
import { ReportsPage } from './ReportsPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const BASE = '/companies/c1'
const catalog = {
  groups: [{ id: 'month', label: 'Mes' }, { id: 'product', label: 'Producto' }, { id: 'store', label: 'Tienda' }],
  time_groups: ['day', 'week', 'month', 'quarter', 'year'],
  figures: [
    { id: 'net_sales', label: 'Ventas netas', kind: 'amount', definition: 'Como en el panel.', without: [], why: '' },
    { id: 'orders', label: 'Pedidos', kind: 'number', definition: 'Documentos.', without: [], why: '' },
    { id: 'average_order_value', label: 'Importe medio', kind: 'amount', definition: 'Entre pedidos.',
      without: ['product'], why: 'se repartirían' },
  ],
  templates: [{
    id: 'stores', name: 'Ventas por tienda', description: 'Cómo va cada tienda.', groups: ['store'],
    figures: ['net_sales', 'orders'], sort: 'net_sales', direction: 'desc', period: 'last12m', rows: null,
  }],
  max_figures: 10, max_rows: 10000,
}
const report = {
  timezone: 'Europe/Madrid', date_from: '2026-01-01', date_to: '2026-03-31', page_size: 50,
  by_currency: [{
    currency: 'EUR', total_rows: 2, shown_rows: 2, chart: null,
    total: { net_sales: '150.00', orders: '3' },
    rows: [
      { groups: [{ key: 'centro', label: 'Centro', code: null }], values: { net_sales: '100.00', orders: '2' } },
      { groups: [{ key: null, label: 'Sin tienda', code: null }], values: { net_sales: '50.00', orders: null } },
    ],
  }],
}
const saved = {
  id: 'v1', name: 'Mis tiendas', screen: 'report', shared: true, mine: false, owner_name: 'Ana', can_delete: false,
  params: { agrupar: 'store', columnas: 'net_sales' },
}

const downloads = { available: true, reason: null, email: 'ana@example.com', max: 10, items: [] as unknown[] }

function fetchFor(extra: Parameters<typeof fakeFetch>[0] = {}) {
  return fakeFetch({
    [`GET ${BASE}/indicators/coverage`]: () => json(200, { timezone: 'Europe/Madrid', first_day: '2026-01-01', last_day: '2026-03-31' }),
    [`GET ${BASE}/reports/catalog`]: () => json(200, catalog),
    [`GET ${BASE}/reports/run`]: () => json(200, report),
    [`GET ${BASE}/saved-views`]: () => json(200, [saved]),
    [`GET ${BASE}/countries`]: () => json(200, { by_currency: [] }),
    [`GET ${BASE}/regions`]: () => json(200, { by_currency: [] }),
    [`GET ${BASE}/origins/values`]: () => json(200, { dimensions: [] }),
    [`GET ${BASE}/report-downloads`]: () => json(200, downloads),
    ...extra,
  })
}

const show = (fetch: ReturnType<typeof fakeFetch>, who: Company = company, route = '/informes') =>
  renderWithApi(<ReportsPage company={who} />, fetch, { route })

describe('los periodos incompletos del gráfico', () => {
  it.each([
    ['day', '2026-02-10', '2026-02-10'], ['week', '2026-02-23', '2026-03-01'], ['month', '2026-02-01', '2026-02-28'],
    ['quarter', '2026-10-01', '2026-12-31'], ['year', '2026-01-01', '2026-12-31'],
  ])('%s: el que empieza el %s acaba el %s', (group, start, end) => {
    expect(lastDayOf(group, start)).toBe(end)
  })

  it('un mes a medias se señala', async () => {
    const half = { ...report, date_to: '2026-04-30', by_currency: [{ ...report.by_currency[0], chart: {
      figure: 'net_sales', points: [{ start: '2026-02-01', value: '100.00' }, { start: '2026-04-01', value: '50.00' }],
    } }] }
    show(fetchFor({
      [`GET ${BASE}/indicators/coverage`]: () => json(200, { timezone: 'Europe/Madrid', first_day: '2026-01-01', last_day: '2026-04-12' }),
      [`GET ${BASE}/reports/run`]: () => json(200, half),
    }), company, '/informes?agrupar=month&columnas=net_sales')
    expect(await screen.findByText(/Las columnas más claras son periodos incompletos/)).toBeInTheDocument()
  })
})

describe('informes a medida', () => {
  it('se abre con los informes ya hechos y los guardados, sin constructor vacío', async () => {
    const fetch = fetchFor()
    show(fetch)

    expect(await screen.findByRole('link', { name: /Ventas por tienda/ })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /Mis tiendas/ })).toHaveTextContent('Compartido por Ana')
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
    expect(callsTo(fetch, `GET ${BASE}/reports/run`)).toHaveLength(0)
  })

  it('parte de uno: pide sus columnas y enseña filas, «Sin …» y el total de la API', async () => {
    const fetch = fetchFor()
    show(fetch)
    await userEvent.click(await screen.findByRole('link', { name: /Ventas por tienda/ }))

    const table = await screen.findByRole('table', { name: 'Informe en EUR' })
    expect(within(table).getByRole('row', { name: /Sin tienda/ })).toHaveTextContent('—')
    expect(within(table).getByRole('row', { name: /Total/ })).toHaveTextContent('150,00')
    const query = callsTo(fetch, `GET ${BASE}/reports/run`)[0].url.searchParams
    expect(query.getAll('group')).toEqual(['store'])
    expect(query.getAll('figure')).toEqual(['net_sales', 'orders'])
    expect([query.get('sort'), query.get('direction'), query.get('date_from'), query.get('date_to')])
      .toEqual(['net_sales', 'desc', '2025-04-01', '2026-03-31'])
  })

  it('compara cada cifra con otro periodo y ordena por la diferencia (D120)', async () => {
    const figures = (net: string, orders: string) => ({ net_sales: net, orders })
    const fetch = fetchFor({ [`GET ${BASE}/reports/run`]: () => json(200, { ...report,
      comparison: { date_from: '2025-01-01', date_to: '2025-03-31', unavailable_reason: null, length_warning: 'No duran lo mismo.' },
      by_currency: [{ ...report.by_currency[0], total_previous: figures('200.00', '4'), total_change: figures('-50.00', '-1'),
        total_change_pct: figures('-25', '-25'),
        rows: [{ ...report.by_currency[0].rows[0], previous: figures('80.00', '2'), change: figures('20.00', '0'),
                 change_pct: figures('25', '0') }] }] }) })
    show(fetch, company, '/informes?agrupar=store&columnas=net_sales,orders&comparar=fechas&comparar_desde=2025-01-01&comparar_hasta=2025-03-31')

    const table = await screen.findByRole('table', { name: 'Informe en EUR' })
    expect(within(table).getByRole('row', { name: /Centro/ })).toHaveTextContent(/100,00antes 80,00Sube\+20,00/)
    expect(within(table).getByRole('row', { name: /Total/ })).toHaveTextContent(/150,00antes 200,00Baja−50,00/)
    expect(screen.getByText(/No duran lo mismo\./)).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText(/^Ordenar por/), 'Diferencia: Ventas netas')
    const query = callsTo(fetch, `GET ${BASE}/reports/run`).at(-1)!.url.searchParams
    expect([query.get('sort'), query.get('direction'), query.get('compare'), query.get('compare_from'), query.get('compare_to')])
      .toEqual(['change_net_sales', 'asc', 'custom', '2025-01-01', '2025-03-31'])
  })

  it('quita y pone columnas, y no ofrece las que no tienen sentido', async () => {
    const fetch = fetchFor()
    show(fetch, company, '/informes?agrupar=store&columnas=net_sales,average_order_value')
    await screen.findByRole('table', { name: 'Informe en EUR' })

    await userEvent.click(screen.getByRole('checkbox', { name: 'Pedidos' }))
    expect(callsTo(fetch, `GET ${BASE}/reports/run`).at(-1)!.url.searchParams.getAll('figure'))
      .toEqual(['net_sales', 'orders', 'average_order_value'])

    await userEvent.selectOptions(screen.getByLabelText('Agrupar por'), 'product')
    expect(screen.queryByRole('checkbox', { name: 'Importe medio' })).not.toBeInTheDocument()
    expect(callsTo(fetch, `GET ${BASE}/reports/run`).at(-1)!.url.searchParams.getAll('figure'))
      .toEqual(['net_sales', 'orders'])
  })

  it('guarda los cambios en un informe propio', async () => {
    const fetch = fetchFor({
      [`GET ${BASE}/saved-views`]: () => json(200, [{ ...saved, mine: true }]),
      [`PATCH ${BASE}/saved-views/v1`]: () => json(200, { ...saved, mine: true }),
    })
    show(fetch, company, '/informes?agrupar=store&columnas=net_sales&vista=v1')

    await userEvent.click(await screen.findByRole('button', { name: 'Guardar cambios' }))
    expect(await screen.findByText('Cambios guardados.')).toBeInTheDocument()
    expect(callsTo(fetch, `PATCH ${BASE}/saved-views/v1`)[0].json)
      .toEqual({ params: { agrupar: 'store', columnas: 'net_sales', periodo: 'thisMonth' } })
  })

  it('programa el Excel de un informe guardado y avisa si lleva clientes', async () => {
    const item = { view_id: 'v1', frequency: 'weekly', has_customers: true }
    const fetch = fetchFor({
      [`GET ${BASE}/saved-views`]: () => json(200, [{ ...saved, params: { agrupar: 'customer', columnas: 'net_sales' } }]),
      [`PUT ${BASE}/report-downloads/v1`]: () => json(200, { ...downloads, items: [item] }),
    })
    show(fetch, company, '/informes?agrupar=customer&columnas=net_sales&vista=v1')

    expect(await screen.findByText(/lleva los identificadores de tus clientes/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cada semana' }))
    expect(await screen.findByRole('status')).toHaveTextContent('Lo recibirás en ana@example.com')
    expect(callsTo(fetch, `PUT ${BASE}/report-downloads/v1`)[0].json).toEqual({ frequency: 'weekly' })
  })

  it('sin correo lo explica, y el enlace del correo abre el informe guardado', async () => {
    const fetch = fetchFor({
      [`GET ${BASE}/report-downloads`]: () => json(200, { ...downloads, available: false, reason: 'Esta instalación no envía correos.' }),
    })
    show(fetch, company, '/informes?vista=v1')

    expect(await screen.findByText('Esta instalación no envía correos.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cada semana' })).not.toBeInTheDocument()
    expect(callsTo(fetch, `GET ${BASE}/reports/run`)[0].url.searchParams.getAll('group')).toEqual(['store'])
  })

  it('quien no puede exportar no ve Excel ni CSV, pero puede imprimir todas las filas', async () => {
    const print = vi.spyOn(window, 'print').mockImplementation(() => {})
    const fetch = fakeFetch(Object.fromEntries(Object.entries({
      'indicators/coverage': { timezone: 'Europe/Madrid', first_day: '2026-01-01', last_day: '2026-03-31' },
      'reports/catalog': catalog, 'reports/run': report, 'saved-views': [], countries: { by_currency: [] },
      regions: { by_currency: [] }, 'origins/values': { dimensions: [] }, 'report-downloads': downloads,
    }).map(([path, body]) => [`GET /companies/c2/${path}`, () => json(200, body)])))
    show(fetch, otherCompany, '/informes?agrupar=store&columnas=net_sales')
    await screen.findByRole('table', { name: 'Informe en EUR' })

    expect(screen.queryByRole('button', { name: 'Excel' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Imprimir' }))
    await vi.waitFor(() => expect(print).toHaveBeenCalled())
    expect(callsTo(fetch, 'GET /companies/c2/reports/run').at(-1)!.url.searchParams.get('page_size')).toBe('1000')
    print.mockRestore()
  })
})

describe('en otros idiomas', () => {
  it.each(['en', 'fr'] as const)('en %s no queda nada en español', async (language) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = show(fetchFor(), company, '/informes?agrupar=store&columnas=net_sales,orders')
      await settled(container)
      expect(leftovers(container, [company.name, 'Mis tiendas', 'Centro', 'Sin tienda', 'Ventas por tienda', 'Cómo va cada tienda.', 'Como en el panel.', 'Documentos.', 'Entre pedidos.', 'Ventas netas', 'Pedidos', 'Importe medio', 'Tienda', 'Producto', 'Mes', 'se repartirían'])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })
})
