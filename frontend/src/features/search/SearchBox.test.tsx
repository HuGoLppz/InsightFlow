/** El buscador (mejora 26, D87): se maneja con el teclado y lo entiende un lector de pantalla. */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { setScreen } from '../../test/screen'
import { CompanyLayout } from '../layout/CompanyLayout'

const found = {
  customers: [{ customer_ref: '12/AB', currency: 'GBP' }],
  products: [{ product_ref: '85123A', product_name: 'WHITE HEART', currency: 'GBP' }],
  orders: [{ document_id: '536365', loads: 2 }],
}
const nothing = { customers: [], products: [], orders: [] }

function Address() {
  const { pathname, search } = useLocation()
  return <output aria-label="dirección">{pathname}{search}</output>
}

function show(answer: (call: Call) => unknown = () => found, dimensions: unknown[] = []) {
  const fetch = fakeFetch({
    'GET /companies/c1/origins/values': () => json(200, { dimensions }),
    'GET /companies/c1/search': (call: Call) => json(200, answer(call)),
    'GET /companies/c1/saved-views': () => json(200, [
      { id: 'v1', name: 'Verano en Francia', screen: 'products', params: { periodo: 'last3m', pais: 'FR', comparar: 'auto' } }]),
  })
  renderWithApi(
    <Routes>
      <Route path="/empresas/:companyId" element={<CompanyLayout companies={[company]} />}>
        <Route path="*" element={<Address />} />
        <Route index element={<Address />} />
      </Route>
    </Routes>, fetch, { route: `/empresas/${company.id}` })
  return fetch
}

const box = () => screen.getByRole('combobox', { name: 'Buscar clientes, productos, pedidos y pantallas' })
const address = () => screen.getByRole('status', { name: 'dirección' })

describe('buscador', () => {
  it('con un carácter no busca; desde dos, agrupa lo encontrado y se elige con las flechas', async () => {
    const fetch = show()
    await userEvent.type(box(), '5')
    expect(box()).toHaveAttribute('aria-expanded', 'false')
    expect(callsTo(fetch, 'GET /companies/c1/search')).toHaveLength(0)

    await userEvent.type(box(), '3')
    const list = await screen.findByRole('listbox')
    await within(list).findByRole('option', { name: /12\/AB/ })
    expect(box()).toHaveAttribute('aria-expanded', 'true')
    expect(within(list).getAllByRole('group').map((g) => g.getAttribute('aria-labelledby')).length).toBe(3)
    expect(within(list).getByRole('group', { name: 'Pedidos' })).toHaveTextContent('En 2 cargas')
    expect(screen.getByText('3 resultados')).toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/search').at(-1)!.url.searchParams.get('q')).toBe('53')

    await userEvent.keyboard('{ArrowDown}{ArrowDown}')
    const second = within(list).getByRole('option', { name: /WHITE HEART/ })
    expect(second).toHaveAttribute('aria-selected', 'true')
    expect(box()).toHaveAttribute('aria-activedescendant', second.id)

    await userEvent.keyboard('{Enter}')
    expect(address()).toHaveTextContent('/empresas/c1/productos?periodo=all&producto=85123A&moneda=GBP&nombre=WHITE+HEART')
    expect(box()).toHaveValue('')
  })

  it('cada resultado lleva a su página, y Escape borra', async () => {
    show()
    await userEvent.type(box(), '53')
    await userEvent.click(await screen.findByRole('option', { name: /12\/AB/ }))
    expect(address()).toHaveTextContent('/empresas/c1/clientes/ficha?cliente=12%2FAB&moneda=GBP')

    await userEvent.type(box(), '53')
    await userEvent.click(await screen.findByRole('option', { name: /536365/ }))
    expect(address()).toHaveTextContent('/empresas/c1/ventas/pedido?numero=536365')

    await userEvent.type(box(), '53{Escape}')
    expect(box()).toHaveValue('')
    expect(box()).toHaveAttribute('aria-expanded', 'false')
  })

  it('también lleva a las pantallas y a las vistas guardadas, sin contar los acentos', async () => {
    show(() => nothing)
    await userEvent.type(box(), 'paises')
    await userEvent.click(within(await screen.findByRole('group', { name: 'Pantallas' })).getByRole('option', { name: /Países/ }))
    expect(address()).toHaveTextContent('/empresas/c1/ventas/paises')

    await userEvent.type(box(), 'verano')
    await userEvent.click(within(await screen.findByRole('group', { name: 'Vistas guardadas' })).getByRole('option', { name: /Verano en Francia/ }))
    expect(address()).toHaveTextContent('/empresas/c1/productos?periodo=last3m&pais=FR')
  })

  it('encuentra las pantallas por otros nombres, y las tiendas, que abren «Hoy» solo con sus ventas (D135)', async () => {
    show(() => nothing, [{ dimension: 'store', values: [{ key: 'label:norte', name: 'Lindera Norte' }] }])
    await userEvent.type(box(), 'iva')
    expect(await screen.findByRole('option', { name: /Impuestos/ })).toBeInTheDocument()

    await userEvent.clear(box())
    await userEvent.type(box(), 'norte')
    await userEvent.click(within(await screen.findByRole('group', { name: 'Ver solo sus ventas' })).getByRole('option', { name: /Lindera Norte/ }))
    expect(decodeURIComponent(address().textContent ?? '')).toBe('/empresas/c1?tienda=label:norte')
  })

  it('si no hay nada, lo dice', async () => {
    show(() => nothing)
    await userEvent.type(box(), 'zz')
    await waitFor(() => expect(screen.getAllByText('Nada coincide con «zz».')).not.toHaveLength(0))
  })

  it('Ctrl+K lleva al campo', async () => {
    show()
    await userEvent.keyboard('{Control>}k{/Control}')
    expect(box()).toHaveFocus()
  })

  it.each(['phone', 'tablet'] as const)('en %s se abre en una ventana, con su botón o con Ctrl+K', async (size) => {
    setScreen(size)
    show()
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Buscar' }))
    expect(screen.getByRole('dialog', { name: 'Buscar' })).toBeInTheDocument()
    expect(box()).toHaveFocus()
    await userEvent.type(box(), '53')
    await userEvent.click(await screen.findByRole('option', { name: /536365/ }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())

    await userEvent.keyboard('{Control>}k{/Control}')
    expect(box()).toHaveFocus()
  })
})
