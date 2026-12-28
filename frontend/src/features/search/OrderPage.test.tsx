/** La página de un pedido (D87). */

import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { OrderPage } from './OrderPage'

const load = (batch: string, net: string, other = '0') => ({
  batch_id: batch, file_name: `${batch}.csv`, confirmed_at: '2026-03-20T10:00:00Z', date: '2026-03-10',
  customers: ['12400'],
  lines: [{ source_row_number: 2, date: '2026-03-10', line_type: 'sale', product_ref: 'P1',
            product_name: 'Taza', quantity: '3', unit_price: '10', amount: '30.00', currency: 'EUR' }],
  totals: [{ currency: 'EUR', net_sales: net, other }],
})
const text = (e: HTMLElement) => (e.textContent ?? '').replace(/\u00a0/g, ' ')

const show = (loads: unknown[], route = '/?numero=F-1') => renderWithApi(
  <OrderPage company={company} />,
  fakeFetch({ 'GET /companies/c1/orders': () => json(200, { number: 'F-1', loads }) }), { route })

describe('página de un pedido', () => {
  it('enseña fecha, cliente, líneas, totales y de qué carga viene', async () => {
    show([load('b1', '30.00', '4.50')])
    const order = await screen.findByRole('region', { name: 'En b1.csv' })
    expect(text(order)).toContain('10/03/2026')
    expect(within(order).getByRole('link', { name: '12400' })).toHaveAttribute('href',
      '/empresas/c1/clientes/ficha?cliente=12400&moneda=EUR')
    expect(within(order).getByRole('link', { name: 'b1.csv' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b1')
    expect(text(within(order).getByRole('table'))).toContain('Taza')
    expect(text(order)).toContain('Ventas netas30,00 EUR')
    expect(text(order)).toContain('Envíos y otros conceptos4,50 EUR')
    expect(screen.queryByText(/cargas con el número/)).not.toBeInTheDocument()
  })

  it('si el número está en varias cargas, lo avisa y no las mezcla', async () => {
    show([load('b1', '30.00'), load('b2', '5.00')])
    expect(await screen.findByText(/Hay 2 cargas con el número F-1/)).toBeInTheDocument()
    expect(screen.getAllByRole('region')).toHaveLength(2)
  })

  it('sin número, lo dice', () => {
    show([], '/')
    expect(screen.getByText(/Falta el número de pedido/)).toBeInTheDocument()
  })
})
