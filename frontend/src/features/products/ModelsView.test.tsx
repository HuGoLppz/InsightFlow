/** «Productos» por modelos, con sus tallas y colores (D124). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { plain, productRoutes } from './productFakes'
import { ProductsPage } from './ProductsPage'

const model = (name: string | null, net: string, products: number) => ({
  key: name ? `label:${name.toLowerCase()}` : 'none', model: name, products, net_sales: net, units: '4',
  share_pct: '50.0', margin: null, compared: null })

function routes(models: unknown[]) {
  return productRoutes({
    'GET /companies/c1/models': () => json(200, {
      timezone: 'Europe/Madrid', date_from: '2010-12-10', date_to: '2011-12-09', comparison: null, definitions: {},
      by_currency: [{ currency: 'GBP', net_sales: '300.00', discounts: '-5.00', models, margin: null, compared: null }] }),
    'GET /companies/c1/models/detail': (call) => json(200, {
      timezone: 'Europe/Madrid', date_from: '2010-12-10', date_to: '2011-12-09', definitions: {},
      currency: 'GBP', key: call.url.searchParams.get('model'), model: 'Polo', net_sales: '100.00', units: '4',
      stock_date: '2011-12-09', stock: '7',
      variants: [
        { size_key: 'label:m', size: 'M', color_key: 'label:rojo', color: 'Rojo', products: 1, net_sales: '80.00',
          units: '3', share_pct: '80.0', stock: '0', margin: null },
        { size_key: 'none', size: null, color_key: 'label:azul', color: 'Azul', products: 1, net_sales: '20.00',
          units: '1', share_pct: '20.0', stock: null, margin: null }] }),
  })
}

const rowsOf = (table: HTMLElement) => within(table).getAllByRole('row').slice(1)
  .map((row) => within(row).getAllByRole('cell').map((cell) => plain(cell.textContent)))

describe('«Productos» por modelos', () => {
  it('empieza por los modelos si los datos los traen (D132), abre uno y enseña cada talla y color con sus existencias', async () => {
    const fetch = routes([model('Camisa', '150.00', 3), model('Polo', '100.00', 2), model(null, '50.00', 1)])
    renderWithApi(<ProductsPage company={company} />, fetch)

    const list = await screen.findByRole('table', { name: /^Modelos en GBP/ })
    expect(rowsOf(list).map((row) => row[0])).toEqual(['Camisa', 'Polo', 'Sin modelo'])
    expect(within(list).queryByRole('link', { name: /Sin modelo/ })).toBeNull()
    await userEvent.click(within(list).getByRole('link', { name: 'Polo' }))

    const variants = await screen.findByRole('table', { name: /^Tallas y colores de Polo/ })
    const rows = rowsOf(variants)
    expect(rows.map((row) => [row[0], row[1], row[2], row[3], row[5]])).toEqual([
      ['M', 'Rojo', '3', '80,00', '0'], ['Sin talla', 'Azul', '1', '20,00', '—']])
    const polo = screen.getByRole('region', { name: 'Polo' })
    expect(plain(polo.textContent)).toContain('Existencias7Unidades el 09/12/2011')
    expect(callsTo(fetch, 'GET /companies/c1/models/detail').at(-1)?.url.searchParams.get('model')).toBe('label:polo')
  })

  it('un producto con modelo lleva a sus demás tallas y colores', async () => {
    const fetch = productRoutes({ 'GET /companies/c1/products/evolution': (call) => json(200, {
      currency: 'GBP', product_ref: call.url.searchParams.get('product_ref'), product_name: 'Polo rojo M', country: null,
      granularity: 'month', points: [], net_sales: '80.00', units: '3', share_pct: '8.0', model_key: 'label:polo', model: 'Polo',
      compared: null, comparison: null }) })
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?producto=22423&moneda=GBP' })
    expect((await screen.findByRole('link', { name: 'Polo' })).getAttribute('href')).toMatch(/modelo=label%3Apolo.*ver=modelos|ver=modelos.*modelo=label%3Apolo/)
  })

  it('sin modelo en los datos, dice cómo tenerlo', async () => {
    const fetch = routes([model(null, '50.00', 1)])
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?ver=modelos' })
    expect(await screen.findByText(/no traen modelo/)).toHaveTextContent('perfil al importar')
    expect(screen.queryByRole('table')).toBeNull()
  })
})
