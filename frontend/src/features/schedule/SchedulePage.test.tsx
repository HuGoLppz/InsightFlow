/** Pantalla «Horarios» (IMPROVEMENTS.md, mejora 18; D81). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { SchedulePage } from './SchedulePage'

const plain = (element: HTMLElement) => (element.textContent ?? '').replace(/\u00a0/g, ' ')

const figures = (net: string, orders: number, avgNet: string, avgOrders: string) =>
  ({ net_sales: net, orders, avg_net_sales: avgNet, avg_orders: avgOrders })
const EMPTY = figures('0', 0, '0.00', '0.00')

function block({ hours = [10, 11], share = '100.0' }: { hours?: number[], share?: string } = {}) {
  const days = Array.from({ length: 7 }, (_, weekday) =>
    ({ weekday, days: 2, ...(weekday === 0 ? figures('3000.00', 4, '1500.00', '2.00') : EMPTY) }))
  const cells = days.flatMap(({ weekday }) => hours.map((hour) => ({
    weekday, hour,
    ...(weekday === 0 && hour === hours[0] ? figures('3000.00', 4, '1500.00', '2.00') : EMPTY),
  })))
  const hour = hours.length ? hours[0] : null
  const ranking = (value: string) => ({ best: [{ weekday: 0, hour, value }], worst: [] })
  return {
    currency: 'EUR', net_sales: '3000.00', orders: 4, has_hours: hours.length > 0,
    timed_share_pct: hours.length ? share : '0.0', days, hours, cells,
    highlights: { net_sales: ranking('1500.00'), orders: ranking('2.00') },
  }
}

const routes = (made = block()) => fakeFetch({
  'GET /companies/c1/indicators/coverage': () =>
    json(200, { timezone: 'Europe/Madrid', first_day: '2025-03-03', last_day: '2025-03-16' }),
  'GET /companies/c1/countries': () => json(200, { by_currency: [], definitions: {} }),
  'GET /companies/c1/origins': () => json(200, { stores: [], channels: [], sellers: [] }),
  'GET /companies/c1/sales-times': () => json(200, {
    date_from: '2025-03-03', date_to: '2025-03-16', timezone: 'Europe/Madrid',
    by_currency: [made], definitions: { average: 'La media es por día.' },
  }),
})

const rowsOf = (table: HTMLElement) => within(table).getAllByRole('row').slice(1)
  .map((row) => [...row.querySelectorAll<HTMLElement>('th, td')].map(plain))

describe('Horarios', () => {
  it('enseña cuándo se vende más y la tabla de días y horas, con sus cifras', async () => {
    renderWithApi(<SchedulePage company={company} />, routes())

    const map = await screen.findByRole('table', { name: /por día y hora, en EUR/ })
    expect(rowsOf(map).map((row) => row.slice(0, 3))).toEqual([
      ['10 h', '1.500', '0'], ['11 h', '0', '0'],
    ])
    const best = screen.getByRole('list', { name: 'Cuándo se vende más' })
    expect(plain(best)).toContain('Lunes, de 10:00 a 11:00')
    expect(plain(best)).toContain('1.500 €')
    expect(plain(screen.getByText(/Tu mejor hora:/))).toContain('Tu mejor hora: lunes, de 10:00 a 11:00, 1.500 € de media.')
    expect(plain(screen.getByText(/Tu mejor día:/))).toMatch(/^Tu mejor día: lunes, /)

    await userEvent.click(screen.getByRole('button', { name: 'Pedidos' }))
    const orders = screen.getByRole('table', { name: /Pedidos de media por día y hora/ })
    expect(rowsOf(orders)[0].slice(0, 2)).toEqual(['10 h', '2'])
  })

  it('tiene la tabla de datos por día de la semana', async () => {
    renderWithApi(<SchedulePage company={company} />, routes())

    const table = await screen.findByRole('table', { name: /por día de la semana, en EUR/ })
    expect(rowsOf(table)[0]).toEqual(['Lunes', '2', '1.500,00', '3.000,00', '2', '4'])
    expect(rowsOf(table)).toHaveLength(7)
  })

  it('sin horas en el archivo, solo enseña los días y dice por qué', async () => {
    renderWithApi(<SchedulePage company={company} />, routes(block({ hours: [] })))

    expect(await screen.findByText(/solo traen la fecha, sin la hora/)).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: /día y hora/ })).not.toBeInTheDocument()
    expect(screen.getByRole('table', { name: /por día de la semana/ })).toBeInTheDocument()
  })

  it('si solo una parte trae la hora, dice cuál', async () => {
    renderWithApi(<SchedulePage company={company} />, routes(block({ share: '75.0' })))

    expect(await screen.findByText(/Las horas salen del/)).toHaveTextContent(/75,0 %/)
  })
})

describe('Horarios con otra semana (D114)', () => {
  it('ordena los días desde el primero de la semana de la empresa', async () => {
    renderWithApi(<SchedulePage company={{ ...company, week_start: 6 }} />, routes())

    const table = await screen.findByRole('table', { name: /por día de la semana, en EUR/ })
    expect(rowsOf(table).map((row) => row[0])).toEqual(
      ['Domingo', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado'])
    const map = screen.getByRole('table', { name: /por día y hora, en EUR/ })
    expect(within(map).getAllByRole('columnheader').map(plain)).toEqual(
      ['Hora', 'Do', 'Lu', 'Ma', 'Mi', 'Ju', 'Vi', 'Sá'])
    expect(rowsOf(map)[0].slice(0, 3)).toEqual(['10 h', '0', '1.500'])
  })
})
