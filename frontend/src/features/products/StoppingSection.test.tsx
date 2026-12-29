/** Productos que se están parando (IMPROVEMENTS.md, mejora 28; D83). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { ProductsPage } from './ProductsPage'
import { plain, productRoutes } from './productFakes'

const ROUTE = 'GET /companies/c1/products/stopping'

describe('productos que se están parando', () => {
  it('enseña los números que explican cada uno y avisa de que puede ser a propósito', async () => {
    renderWithApi(<ProductsPage company={company} />, productRoutes(), { route: '/?ver=parados' })

    const region = await screen.findByRole('region', { name: 'Productos que se están parando' })
    const table = await within(region).findByRole('table')
    const row = plain(within(table).getAllByRole('row')[1].textContent)
    for (const text of ['TAZA ROJA', 'cada 20 días', '20/11/2011', '41 días', '100,00']) expect(row).toContain(text)
    expect(within(table).getByRole('link', { name: 'TAZA ROJA' })).toHaveAttribute('href', expect.stringContaining('producto=T1'))
    expect(plain(region.textContent)).toContain('Puede que se agotara o que se dejara de vender a propósito')
  })

  it('ordena por días sin venderse', async () => {
    const fetch = productRoutes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?ver=parados' })
    const region = await screen.findByRole('region', { name: 'Productos que se están parando' })

    await userEvent.click(await within(region).findByRole('button', { name: 'Lleva sin venderse' }))

    await waitFor(() => expect(callsTo(fetch, ROUTE).at(-1)!.url.searchParams.get('order')).toBe('days_without'))
  })

  it('sigue el filtro por tienda, canal y vendedor (D80)', async () => {
    const fetch = productRoutes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?ver=parados&tienda=centro&vendedor=ana' })
    await screen.findByRole('region', { name: 'Productos que se están parando' })

    await waitFor(() => expect(callsTo(fetch, ROUTE)).not.toHaveLength(0))
    const { searchParams } = callsTo(fetch, ROUTE).at(-1)!.url
    expect([searchParams.get('store'), searchParams.get('seller')]).toEqual(['centro', 'ana'])
  })

  it('lo dice si ninguno cumple la regla', async () => {
    renderWithApi(<ProductsPage company={company} />, productRoutes({ [ROUTE]: () => json(200, {
      last_day: '2011-12-09', total: 0, items: [], next_cursor: null, definitions: {},
    }) }), { route: '/?ver=parados' })

    expect(await screen.findByText('Ningún producto cumple la regla para estar en esta lista.')).toBeInTheDocument()
  })
})
