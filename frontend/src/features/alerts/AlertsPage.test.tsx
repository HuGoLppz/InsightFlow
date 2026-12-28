/** Avisos (D111). */

import { screen, waitFor, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from '../../App'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

const base = { currency: 'EUR', created_at: '2026-04-02T10:00:00Z', read: false, value: null,
               reference: null, change_pct: null, months: null, days: null }
const items = [
  { ...base, id: 'a1', kind: 'sales_drop', period: '2026-03-01', value: '790.00', reference: '1000.00', change_pct: '-21.0' },
  { ...base, id: 'a2', kind: 'returns_up', period: '2026-03-01', value: '40.00', reference: '20.00', months: 3, read: true },
  { ...base, id: 'a3', kind: 'no_data', currency: '', period: '2026-03-31', days: 36, read: true },
]

const routes = (list = items) => fakeFetch({
  'GET /companies': () => json(200, [company]),
  'GET /auth/me': () => json(200, { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }),
  'GET /companies/c1/alerts': () => json(200, { items: list, unread: list.filter((a) => !a.read).length }),
  'POST /companies/c1/alerts/read': () => new Response(null, { status: 204 }),
})

const route = '/empresas/c1/avisos'
const plain = (element: HTMLElement) => (element.textContent ?? '').replace(/\u00a0/g, ' ')

describe('Avisos', () => {
  it('dice qué pasa y enlaza con la pantalla que lo explica', async () => {
    renderWithApi(<App />, routes(), { route })

    const [drop, returns, stale] = within(await screen.findByRole('list', { name: 'Avisos' })).getAllByRole('listitem')
    expect(plain(drop)).toContain('Las ventas netas de marzo de 2026 bajaron')
    expect(plain(drop)).toContain('790,00 EUR, un 21,0 % menos que el mes anterior (1.000,00 EUR)')
    expect(within(drop).getByRole('link')).toHaveAttribute('href',
      '/empresas/c1?desde=2026-03-01&hasta=2026-03-31&comparar=fechas&comparar_desde=2026-02-01&comparar_hasta=2026-02-28')
    expect(plain(returns)).toContain('lo habitual son 20,00 EUR al mes (la media de los 3 meses anteriores)')
    expect(within(returns).getByRole('link')).toHaveAttribute('href', '/empresas/c1/ventas/devoluciones?desde=2026-03-01&hasta=2026-03-31')
    expect(plain(stale)).toContain('Hace 36 días que no hay ventas nuevas')
    expect(within(stale).getByRole('link')).toHaveAttribute('href', '/empresas/c1/datos/importar')
  })

  it('enseña cuántos hay sin leer en la navegación y apunta como leídos los que se ven', async () => {
    const fetch = routes()
    renderWithApi(<App />, fetch, { route })

    expect(await screen.findByRole('link', { name: /Avisos\s*1\s*sin leer/ })).toBeInTheDocument()
    await waitFor(() => expect(callsTo(fetch, 'POST /companies/c1/alerts/read')[0]?.json).toEqual({ ids: ['a1'] }))
    expect(screen.getAllByText('Nuevo')).toHaveLength(1)
  })

  it('sin avisos, lo dice', async () => {
    renderWithApi(<App />, routes([]), { route })

    expect(await screen.findByText('No hay ningún aviso.')).toBeInTheDocument()
  })
})
