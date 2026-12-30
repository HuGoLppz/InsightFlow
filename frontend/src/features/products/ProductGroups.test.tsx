/** Grupos A, B y C en «Productos» (IMPROVEMENTS.md, mejora 29; D82). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { ProductsPage } from './ProductsPage'
import { plain, productRoutes } from './productFakes'

const LIST = 'GET /companies/c1/products'

describe('productos que sostienen el negocio', () => {
  it('resume cada grupo en una línea y avisa de los que quedan fuera', async () => {
    renderWithApi(<ProductsPage company={company} />, productRoutes())

    const card = await screen.findByRole('region', { name: 'Productos que sostienen el negocio' })
    const lines = (await within(card).findAllByRole('listitem')).map((item) => plain(item.textContent))
    expect(lines).toEqual([
      'Grupo A38 productos, el 12,0 % de tu catálogo, hacen el 80,0 % de tus ventas.',
      'Grupo B60 productos, el 18,9 % de tu catálogo, hacen el 15,0 %.',
      'Grupo C1 producto, el 0,3 % de tu catálogo, hace el 5,0 %.',
    ])
    expect(plain(card.textContent)).toContain('2 productos con ventas netas de 0 o negativas (−5,00 GBP)')
  })

  it('pone el grupo de cada producto en la lista y deja ver solo uno', async () => {
    const fetch = productRoutes()
    renderWithApi(<ProductsPage company={company} />, fetch)
    const table = await screen.findByRole('table', { name: /Productos en GBP/ })
    await waitFor(() => expect(plain(table.textContent)).toContain('22423 · Grupo A'))

    await userEvent.click(within(screen.getByRole('group', { name: 'Por ventas' })).getByRole('button', { name: 'Medias (B)' }))

    await waitFor(() => expect(callsTo(fetch, LIST).at(-1)!.url.searchParams.get('group')).toBe('b'))
  })

  it('se llega a cada forma de ver con un clic', async () => {
    renderWithApi(<ProductsPage company={company} />, productRoutes())
    const views = await screen.findByRole('group', { name: 'Ver por' })
    expect(within(views).getAllByRole('button').map((button) => button.textContent)).toEqual(['Modelos', 'Productos', 'Categorías', 'Se paran'])

    await userEvent.click(within(views).getByRole('button', { name: 'Se paran' }))
    expect(await screen.findByRole('region', { name: 'Productos que se están parando' })).toBeInTheDocument()
  })

  it('sin reparto no enseña la tarjeta', async () => {
    const fetch = productRoutes({ 'GET /companies/c1/products/groups': () => json(200, {
      currency: 'GBP', products: 1, groups: [], excluded_products: 1, excluded_net_sales: '-5.00', definitions: {},
    }) })
    renderWithApi(<ProductsPage company={company} />, fetch)

    expect(await screen.findByText(/Ningún producto tiene ventas netas positivas/)).toBeInTheDocument()
  })
})
