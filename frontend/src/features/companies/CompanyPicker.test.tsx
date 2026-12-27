/** «Elige una empresa» con varias: cada una con sus cifras (D110). */

import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company, otherCompany } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { CompanyPicker } from './CompanyPicker'

const OVERVIEW = 'GET /companies/overview'
const ind = (value: string | number | null, reason: string | null = null) =>
  ({ value, available: value !== null, reason })
const figures = {
  role: 'owner', is_example: false, comparison_unavailable_reason: null,
  month: '2026-03-01', last_day: '2026-04-03', last_load_at: '2026-04-05T09:30:00Z',
}
const overview = [
  { ...figures, id: 'c1', name: company.name, unread_alerts: 2, by_currency: [
    { currency: 'EUR', net_sales: '450.0000', change: ind('50'), orders: ind(2) },
    { currency: 'GBP', net_sales: '7.0000', change: ind(null, 'no hay datos en GBP'), orders: ind(1) },
  ] },
  { ...figures, id: 'c2', name: otherCompany.name, unread_alerts: 0, month: null, last_day: null,
    last_load_at: null, by_currency: [] },
]
const routes = { [OVERVIEW]: () => json(200, overview), 'GET /companies/deleted': () => json(200, []) }
const plain = (element: HTMLElement) => (element.textContent ?? '').replace(/\u00a0/g, ' ')

describe('«Elige una empresa» con varias', () => {
  it('enseña las cifras de cada una, cada moneda aparte y sin totales', async () => {
    renderWithApi(<CompanyPicker companies={[company, otherCompany]} onCreated={() => {}} />, fakeFetch(routes))

    expect(await screen.findByText('Avisos sin leer: 2')).toBeInTheDocument()
    const [first, second] = within(screen.getByRole('list')).getAllByRole('listitem')
    expect(plain(first)).toContain('Ventas netas de marzo de 2026')
    expect(plain(first)).toContain('450,00 EUR')
    expect(plain(first)).toContain('+50,0 %')
    expect(plain(first)).toContain('Sin variación: no hay datos en GBP')
    expect(plain(first)).toContain('Última venta: 03/04/2026')
    expect(plain(second)).toContain('Sin ventas confirmadas')
    expect(plain(document.body)).not.toMatch(/total/i)
  })

  it('con una sola empresa no las pide', () => {
    const fetch = fakeFetch(routes)
    renderWithApi(<CompanyPicker companies={[company]} onCreated={() => {}} />, fetch)

    expect(callsTo(fetch, OVERVIEW)).toHaveLength(0)
  })
})
