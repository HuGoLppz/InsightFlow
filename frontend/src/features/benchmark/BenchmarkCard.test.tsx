/** Comparación con otras tiendas (D115), en «Ajustes». */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { BenchmarkCard } from './BenchmarkCard'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const sectors = [{ id: 'moda', label: 'Moda y calzado' }, { id: 'hogar', label: 'Hogar y decoración' }]
const off = { sector: null, sectors, month: null, by_currency: [] }
const figure = { definition: 'Cómo se calcula.', money: true }
const on = {
  sector: 'moda', sectors, month: '2026-03-01',
  by_currency: [{ currency: 'EUR', metrics: [
    { ...figure, metric: 'average_order_value', label: 'Importe medio por pedido',
      own: '190.00', p25: '123', median: '145', p75: '168', quarter: 4 },
    { ...figure, metric: 'return_rate_pct', label: 'Tasa de devolución', money: false,
      own: '2.5', p25: null, median: null, p75: null, quarter: null },
  ] }],
}

const PATH = '/companies/c1/benchmark'

describe('comparación con otras tiendas', () => {
  it('viene apagada y el propietario la activa eligiendo un sector', async () => {
    let current: unknown = off
    const fetch = fakeFetch({
      [`GET ${PATH}`]: () => json(200, current),
      [`PUT ${PATH}`]: () => json(200, current = on),
    })
    renderWithApi(<BenchmarkCard company={company} />, fetch)

    expect(await screen.findByText(/Nunca se usan ni se enseñan tus ventas totales/)).toBeInTheDocument()
    const select = screen.getByLabelText('Tu sector')
    expect(select).toHaveValue('')
    await userEvent.selectOptions(select, 'moda')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(callsTo(fetch, `PUT ${PATH}`)[0].json).toEqual({ sector: 'moda' })
    const row = await screen.findByRole('row', { name: /Importe medio/ })
    expect(plain(row.textContent)).toContain('190,00 EUR')
    expect(plain(row.textContent)).toContain('145,00 EUR')
    expect(within(row).getByText('En el cuarto más alto')).toBeInTheDocument()
    const returns = screen.getByRole('row', { name: /Tasa de devolución/ })
    expect(returns.textContent).toContain('Aún no hay bastantes tiendas para comparar')
  })

  it('quien no es propietario no la activa y, sin participar, no ve nada', async () => {
    const reader = { ...company, permissions: ['view' as const] }
    const fetch = fakeFetch({ [`GET ${PATH}`]: () => json(200, off) })
    renderWithApi(<BenchmarkCard company={reader} />, fetch)

    await expect.poll(() => callsTo(fetch, `GET ${PATH}`).length).toBe(1)
    expect(screen.queryByText('Comparación con otras tiendas')).not.toBeInTheDocument()
  })
})
