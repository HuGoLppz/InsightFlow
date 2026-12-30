/** Productos que se compran juntos (IMPROVEMENTS.md, mejora 10; D84). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { ProductsPage } from './ProductsPage'
import { plain, productRoutes } from './productFakes'

const ROUTE = 'GET /companies/c1/products/together'

const answer = (over: object) => ({ [ROUTE]: () => json(200, {
  currency: 'GBP', product_ref: '22423', orders: 100, product_orders: 40, lines_without_order: 0,
  min_orders: 20, items: [], definitions: {}, ...over,
}) })

describe('productos que se compran juntos', () => {
  it('dice con qué va el producto elegido, y cambia al elegir otro', async () => {
    const fetch = productRoutes()
    renderWithApi(<ProductsPage company={company} />, fetch)

    const card = await screen.findByRole('region', { name: 'Productos que se compran juntos' })
    const [line] = await within(card).findAllByRole('listitem')
    expect(plain(line.textContent)).toBe(
      'ROSES TEACUPEn el 25,0 % de los pedidos con REGENCY CAKESTAND también va (20 pedidos). '
      + '3,25 veces lo esperable.')

    expect(within(line).getByRole('link', { name: 'ROSES TEACUP' })).toHaveAttribute('href', expect.stringContaining('producto=R1'))
    await userEvent.click(await screen.findByRole('link', { name: 'PARTY BUNTING' }))

    await waitFor(() => expect(callsTo(fetch, ROUTE).at(-1)!.url.searchParams.get('product')).toBe('47566'))
  })

  it('avisa cuando faltan números de pedido', async () => {
    renderWithApi(<ProductsPage company={company} />,
                  productRoutes(answer({ orders: 0, product_orders: 0, lines_without_order: 12 })))

    expect(await screen.findByText(/no traen número de pedido: no se puede saber/)).toBeInTheDocument()
  })

  it('cuenta las líneas sin número de pedido que deja fuera', async () => {
    renderWithApi(<ProductsPage company={company} />, productRoutes(answer({ lines_without_order: 3 })))

    expect(await screen.findByText(/3 líneas de venta sin número de pedido no cuentan/)).toBeInTheDocument()
    expect(screen.getByText(/Ningún producto coincide con este en 20 pedidos o más/)).toBeInTheDocument()
  })
})
