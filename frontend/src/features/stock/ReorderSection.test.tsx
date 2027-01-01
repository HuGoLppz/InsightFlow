/** Qué pedir y cuánto (D143). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { Reorder } from '../../api/types'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ReorderSection } from './ReorderSection'

const PLAN: Reorder = {
  snapshot_date: '2026-06-30', days_used: 90, safety_days: 7, cover_days: 30, definitions: { when: 'Cuando se acaba.' },
  suppliers: [
    { key: 's:Norte', name: 'Norte', lead_days: 10, own_lead: true, products: 1, units: 42, cost: { EUR: '84.0000' }, without_cost: 0 },
    { key: 'none', name: null, lead_days: 14, own_lead: false, products: 1, units: 5, cost: {}, without_cost: 1 },
  ],
  items: [
    { product_ref: 'A', product_name: 'Café', supplier_key: 's:Norte', supplier: 'Norte', quantity: '0', daily_units: '1.00',
      days_left: '0.0', order: 42, sold_out: true, cost: '84.0000', currency: 'EUR' },
    { product_ref: 'B', product_name: null, supplier_key: 'none', supplier: null, quantity: '3', daily_units: '0.50',
      days_left: '6.0', order: 5, sold_out: false, cost: null, currency: null },
  ],
}
const ORDERS = 'GET /companies/c1/stock/orders'
const LEAD = 'PUT /companies/c1/stock/orders/lead-time'
const routes = (plan: Reorder = PLAN) => fakeFetch({
  [ORDERS]: () => json(200, plan), [LEAD]: () => new Response(null, { status: 204 }),
})
const plain = (element: HTMLElement) => (element.textContent ?? '').replace(/\s/g, ' ')

describe('Qué pedir', () => {
  it('dice cuánto pedir de cada producto, y avisa de los agotados', async () => {
    renderWithApi(<ReorderSection company={company} />, routes())

    const [, coffee, other] = within(await screen.findByRole('table')).getAllByRole('row')
    expect(plain(coffee)).toMatch(/Café.*Agotado.*Norte.*84,00 €.*42 unidades/)
    expect(plain(other)).toMatch(/B.*—.*5 unidades/)
  })

  it('pide la cuenta con el margen y los días de la dirección, y no con uno imposible', async () => {
    const fetch = routes()
    renderWithApi(<ReorderSection company={company} />, fetch, { route: '/?margen=20&cubrir=9999' })

    await screen.findByRole('table')
    expect(Object.fromEntries(callsTo(fetch, ORDERS)[0].url.searchParams)).toEqual({ safety_days: '20', cover_days: '30' })
  })

  it('filtra por proveedor', async () => {
    renderWithApi(<ReorderSection company={company} />, routes())

    await userEvent.selectOptions(await screen.findByLabelText('Proveedor'), 'Norte')
    expect(within(screen.getByRole('table')).getAllByRole('row')).toHaveLength(2)
  })

  it('guarda lo que tarda un proveedor y vuelve a echar la cuenta; vacío, el de todos', async () => {
    const fetch = routes()
    renderWithApi(<ReorderSection company={company} />, fetch)

    await userEvent.click(await screen.findByText('Proveedores y cuánto tardan'))
    const row = screen.getByRole('listitem', { name: 'Norte' })
    await userEvent.clear(within(row).getByLabelText('Días que tarda Norte'))
    await userEvent.click(within(row).getByRole('button', { name: 'Guardar' }))

    await waitFor(() => expect(callsTo(fetch, LEAD)[0].json).toEqual({ supplier: 's:Norte', days: null }))
    await waitFor(() => expect(callsTo(fetch, ORDERS)).toHaveLength(2))
  })

  it('quien solo mira ve el plazo, sin cambiarlo', async () => {
    renderWithApi(<ReorderSection company={{ ...company, role: 'reader', permissions: [] }} />, routes())

    await userEvent.click(await screen.findByText('Proveedores y cuánto tardan'))
    expect(screen.getByRole('listitem', { name: 'Norte' })).toHaveTextContent('10 días')
    expect(screen.queryByLabelText('Días que tarda Norte')).not.toBeInTheDocument()
  })

  it('si no falta nada, lo dice', async () => {
    renderWithApi(<ReorderSection company={company} />, routes({ ...PLAN, items: [], suppliers: [] }))

    expect(await screen.findByText('Ahora no hace falta pedir nada.')).toBeInTheDocument()
  })
})
