/** «Existencias» (D102). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Stock, StockItem } from '../../api/types'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { StockPage } from './StockPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const VIEW = 'GET /companies/c1/stock'

const item = (ref: string, more: Partial<StockItem> = {}): StockItem => ({
  product_ref: ref, product_name: `Producto ${ref}`, category: null, quantity: '5.000', unit_cost: '2.0000',
  currency: 'EUR', cost_source: 'file', value: '10.0000', units_sold: '90.000', coverage_days: '5.0',
  sell_through: '94.7', stopped: false, running_out: false, negative: false, last_sale_date: null,
  days_without_sale: null, never_sold: false, ...more,
})

const EMPTY: Stock = {
  coverage_days: 14, snapshot: null, history_days: 0, days_used: null, last_sale_date: null,
  sales_behind: false, stores: [], categories: [], products: 0, units: '0', value: [], stopped_value: [],
  stopped_products: 0, negative_products: 0, products_without_value: 0, costs_from_sales: 0, items: [],
  missing: [], definitions: {},
}

const FULL: Stock = {
  ...EMPTY,
  snapshot: {
    id: 's1', snapshot_date: '2026-06-30', filename: 'stock.csv', currency: 'EUR',
    created_at: '2026-06-30T10:00:00Z', created_by: 'Ana',
  },
  history_days: 200, days_used: 90, products: 2, units: '45.000',
  value: [{ currency: 'EUR', value: '155.0000' }], stopped_value: [{ currency: 'EUR', value: '20.0000' }],
  stopped_products: 1,
  items: [item('A', { running_out: true }),
          item('B', { stopped: true, value: '20.0000', coverage_days: null, days_without_sale: 171 })],
  missing: [{ product_ref: 'C', product_name: 'Té verde', category: null, units_sold: '9.000' }],
}

const routes = (view: Stock) => fakeFetch({
  [VIEW]: () => json(200, view),
  'GET /companies/c1/stock/snapshots': () => json(200, view.snapshot ? [view.snapshot] : []),
})

const plain = (text: string | null) => (text ?? '').replace(/\s/g, ' ')

describe('existencias', () => {
  it('sin foto explica qué subir y ofrece una muestra', async () => {
    renderWithApi(<StockPage company={company} />, routes(EMPTY))

    expect(await screen.findByText(/Todavía no hay existencias/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Descargar un archivo de muestra' })).toHaveAttribute(
      'href', '/existencias-de-muestra.csv')
  })

  it('enseña la fecha, el valor, lo parado, lo que se acaba y lo que falta', async () => {
    renderWithApi(<StockPage company={company} />, routes(FULL))

    expect(await screen.findByText('Foto del 30/06/2026')).toBeInTheDocument()
    expect(plain(screen.getByRole('group', { name: 'Valor de las existencias' }).textContent)).toContain('155,00 EUR')
    const stopped = screen.getByRole('region', { name: 'Parados' })
    expect(plain(stopped.textContent)).toContain('171 días')
    expect(within(screen.getByRole('region', { name: 'Se acaban antes' })).getByText('Producto A')).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Se venden y no están en la lista' })).toHaveTextContent('Té verde')
  })

  it('cada producto lleva a su ficha, salvo los que nunca se han vendido', async () => {
    const never = item('Z', { never_sold: true })
    renderWithApi(<StockPage company={company} />, routes({ ...FULL, items: [...FULL.items, never] }))

    // Lo que falta en el archivo no trae moneda: vale la de las existencias, si solo hay una.
    expect(await screen.findByRole('link', { name: 'Té verde' })).toHaveAttribute('href',
      '/empresas/c1/productos?periodo=all&ver=productos&producto=C&nombre=T%C3%A9+verde&moneda=EUR')
    expect(screen.getAllByRole('link', { name: 'Producto A' }).length).toBeGreaterThan(0)
    expect(screen.queryByRole('link', { name: 'Producto Z' })).not.toBeInTheDocument()
  })

  it('pide con los días que elige quien mira', async () => {
    const fetch = routes(FULL)
    renderWithApi(<StockPage company={company} />, fetch, { route: '/?dias=30' })

    await waitFor(() => expect(callsTo(fetch, VIEW).at(-1)!.url.searchParams.get('coverage_days')).toBe('30'))
  })

  it('lee el archivo, lo revisa y guarda la foto', async () => {
    const fetch = fakeFetch({
      [VIEW]: () => json(200, EMPTY),
      'POST /companies/c1/stock/inspect': () => json(200, {
        format: 'csv', sheets: [], sheet_name: null, encoding: 'utf-8', csv_delimiter: ';', skip_rows: 0,
        columns: ['Código', 'Cantidad'], sample_rows: [], suggestions: { product_ref: 'Código', quantity: 'Cantidad' },
        remembered: false, decimal_separator: ',', default_currency: 'EUR', today: '2026-06-30',
      }),
      'POST /companies/c1/stock/preview': () => json(200, {
        rows: 2, rows_with_errors: 1, repeated_rows: 0, products: 1, negative_products: 0,
        issues: [{ row: 3, column: 'Cantidad', message: '«x» no es un número válido' }],
        items: [{ product_ref: 'A', product_name: null, store: null, quantity: '2.000', unit_cost: null }],
      }),
      'POST /companies/c1/stock/snapshots': () => json(201, FULL.snapshot),
    })
    renderWithApi(<StockPage company={company} />, fetch)

    await userEvent.upload(await screen.findByLabelText('Archivo de existencias'),
                           new File(['Código;Cantidad\nA;2\nB;x\n'], 's.csv', { type: 'text/csv' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Revisar' }))
    expect(await screen.findByText(/Fila 3, «Cantidad»/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Guardar la foto' }))

    await waitFor(() => expect(callsTo(fetch, 'POST /companies/c1/stock/snapshots')).toHaveLength(1))
    const form = callsTo(fetch, 'POST /companies/c1/stock/snapshots')[0].form!
    expect(form.get('snapshot_date')).toBe('2026-06-30')
    expect(JSON.parse(String(form.get('options'))).columns).toEqual({ product_ref: 'Código', quantity: 'Cantidad' })
  })

  it('quien no importa ni revierte no puede subir ni borrar', async () => {
    renderWithApi(<StockPage company={{ ...company, permissions: ['view'] }} />, routes(FULL))

    await screen.findByText('Foto del 30/06/2026')
    expect(screen.queryByRole('button', { name: 'Subir otro archivo' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Borrar la foto/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('group', { name: 'Exportar las existencias' })).not.toBeInTheDocument()
  })
})

describe('en otros idiomas', () => {
  it.each(['en', 'fr'] as const)('en %s no queda nada en español', async (language) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = renderWithApi(<StockPage company={company} />, routes(FULL))
      await settled(container)
      expect(leftovers(container, [company.name, 'Producto A', 'Producto B'])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })
})
