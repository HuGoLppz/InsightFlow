/** Cuadrar con tu programa (D91). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../../App'
import type { Reconciliation } from '../../api/types'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ReconciliationPage } from './ReconciliationPage'
import { parseTotal } from './parseTotal'

const answer: Reconciliation = {
  timezone: 'Europe/Madrid', currency: 'EUR', date_from: '2026-03-01', date_to: '2026-03-31',
  total: '1500.00', net_sales: '1000.00', difference: '500.00', expected: '1210.00',
  unexplained: '290.00', matches: false,
  reasons: [{ key: 'tax', label: 'Impuestos', explanation: 'Tu total los lleva.', amount: '210.00',
              lines: 3, unknown_lines: 0 }],
  checks: [{ key: 'errors', label: 'Filas con error que no entraron', explanation: 'Sin cifra.', lines: 2,
             amount: null, batches: [{ batch_id: 'b1', source_filename: 'ventas.csv', lines: 2, amount: null }] }],
  hints: ['Comprueba la zona horaria.'],
}

const api = () => fakeFetch({
  'GET /companies': () => json(200, [company]),
  'GET /auth/me': () => json(200, { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }),
  'GET /companies/c1/indicators': () => json(200, { current: { by_currency: [{ currency: 'EUR' }] } }),
  'GET /companies/c1/reconciliation': () => json(200, answer),
})

const route = '/empresas/c1/datos/cuadrar?desde=2026-03-01&hasta=2026-03-31'

describe('cuadrar con tu programa', () => {
  it('envía el total y lo que incluye, y enseña la cuenta con lo que no se explica', async () => {
    const fetch = api()
    renderWithApi(<App />, fetch, { route })

    await userEvent.type(await screen.findByLabelText('Total que da tu programa'), '1.500,00')
    await userEvent.click(screen.getByLabelText('Suma los gastos de envío'))
    await screen.findByRole('option', { name: 'EUR' })
    await userEvent.click(screen.getByRole('button', { name: 'Comparar' }))

    const result = await screen.findByRole('region', { name: /Del 01\/03\/2026/ })
    expect(within(result).getByText('Sin explicar').nextSibling).toHaveTextContent('290,00')
    expect(within(result).getByRole('status')).toHaveTextContent('dice más')
    expect(screen.getByRole('link', { name: 'ventas.csv' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b1')
    const sent = callsTo(fetch, 'GET /companies/c1/reconciliation')[0].url.searchParams
    expect(sent.get('total')).toBe('1500.00')
    expect(sent.get('includes_shipping')).toBe('true')
    expect(sent.get('after_returns')).toBe('true')
  })

  it('sin fechas, propone el último mes entero con ventas (D135)', async () => {
    const show = (last: string) => renderWithApi(<ReconciliationPage company={company} />, fakeFetch({
      'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: '2025-01-10', last_day: last }),
      'GET /companies/c1/indicators': () => json(200, { current: { by_currency: [{ currency: 'EUR' }] } }),
    }), { route: '/' })
    const { unmount } = show('2026-12-20')
    await waitFor(() => expect(screen.getByLabelText('Desde')).toHaveValue('2026-11-01'))
    expect(screen.getByLabelText('Hasta')).toHaveValue('2026-11-30')
    unmount()
    show('2026-01-31')
    await waitFor(() => expect(screen.getByLabelText('Desde')).toHaveValue('2026-01-01'))
  })

  it('avisa si el total no se entiende, sin preguntar a la API', async () => {
    const fetch = api()
    renderWithApi(<App />, fetch, { route })

    await userEvent.type(await screen.findByLabelText('Total que da tu programa'), 'mil')
    await screen.findByRole('option', { name: 'EUR' })
    await userEvent.click(screen.getByRole('button', { name: 'Comparar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('No se entiende')
    expect(callsTo(fetch, 'GET /companies/c1/reconciliation')).toHaveLength(0)
  })

  it.each([['1.234,56', '1234.56'], ['1234.56', '1234.56'], ['1.234', '1234'], ['12 345 €', '12345'],
           ['-3,5', '-3.5'], ['−3,5', '-3.5'], ['1,2,3', null], ['', null]])('lee «%s»', (written, expected) => {
    expect(parseTotal(written)).toBe(expected)
  })
})
