/** El resumen de impuestos (D101): qué pide, qué separa y qué se descarga. */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { partDays, partName, periodName } from './taxPeriod'
import { TaxesPage } from './TaxesPage'

const SPAIN = { country_key: 'ES', country_code: 'ES', country_label: null }
const FRANCE = { country_key: 'FR', country_code: 'FR', country_label: null }

const euros = {
  currency: 'EUR', net_sales: '165.0000', base: '115.0000', tax: '20.9000', total: '135.9000', untaxed: '50.0000',
  shipping: '6.0000', shipping_tax: null,
  rates: [{ rate: '21', base: '90.0000', tax: '18.9000', total: '108.9000' },
          { rate: null, base: '25.0000', tax: '2.0000', total: '27.0000' }],
  periods: [
    { start: '2026-01-01', base: '115.0000', tax: '20.9000', total: '135.9000', untaxed: '0', untaxed_rows: [],
      rows: [{ ...SPAIN, rate: '21', base: '90.0000', tax: '18.9000', total: '108.9000' },
             { ...SPAIN, rate: null, base: '25.0000', tax: '2.0000', total: '27.0000' }] },
    { start: '2026-04-01', base: '0', tax: '0', total: '0', untaxed: '50.0000', rows: [],
      untaxed_rows: [{ ...FRANCE, net_sales: '50.0000' }] },
  ],
}

function api(blocks: unknown[] = [euros]) {
  return fakeFetch({
    'GET /companies/c1/indicators/coverage': () =>
      json(200, { timezone: 'Europe/Madrid', first_day: '2025-03-01', last_day: '2026-05-20' }),
    'GET /companies/c1/countries': () => json(200, { by_currency: [] }),
    'GET /companies/c1/origins/values': () => json(200, { dimensions: [] }),
    'GET /companies/c1/taxes': ({ url }) => json(200, {
      timezone: 'Europe/Madrid', date_from: url.searchParams.get('date_from'), date_to: url.searchParams.get('date_to'),
      granularity: url.searchParams.get('granularity'), by_currency: blocks,
      definitions: { rate: 'El tipo no se deduce.' },
    }),
  })
}

describe('los periodos', () => {
  it.each([
    ['todo', '2026-01-01', '2026-12-31', '2026'],
    ['t1', '2026-01-01', '2026-03-31', 'primer trimestre de 2026'],
    ['t4', '2026-10-01', '2026-12-31', 'cuarto trimestre de 2026'],
    ['02', '2026-02-01', '2026-02-28', 'febrero de 2026'],
  ])('%s va del %s al %s', (part, from, to, name) => {
    expect(partDays('2026', part)).toEqual({ from, to })
    expect(partName('2026', part)).toBe(name)
  })

  it('cada trimestre por su nombre', () => {
    expect(periodName('2026-07-01', 'quarter')).toBe('tercer trimestre de 2026')
    expect(periodName('2026-07-01', 'month')).toBe('julio de 2026')
  })
})

/** Abre un botón de la barra y elige una de sus opciones. */
async function pick(menu: string, option: string) {
  await userEvent.click(screen.getByRole('button', { name: new RegExp(`^${menu}:`) }))
  await userEvent.click(within(screen.getByRole('dialog', { name: menu })).getByRole('button', { name: option }))
}

describe('la pantalla', () => {
  it('abre con el último año y separa lo que no tiene tipo y lo que no tiene impuesto', async () => {
    const fetch = api()
    renderWithApi(<TaxesPage company={company} />, fetch)

    expect(await screen.findByRole('heading', { name: 'Resumen de impuestos: 2026' })).toBeInTheDocument()
    const asked = callsTo(fetch, 'GET /companies/c1/taxes')[0].url.searchParams
    expect([asked.get('date_from'), asked.get('date_to'), asked.get('granularity')])
      .toEqual(['2026-01-01', '2026-12-31', 'month'])

    const byRate = screen.getByRole('table', { name: 'Impuestos por tipo en EUR' })
    expect(within(byRate).getByRole('row', { name: /^21/ })).toHaveTextContent('90,0018,90108,90')
    expect(within(byRate).getByRole('row', { name: /Sin tipo/ })).toHaveTextContent('25,00')
    expect(within(byRate).getByRole('row', { name: /Suma/ })).toHaveTextContent('115,0020,90135,90')
    const byPeriod = screen.getByRole('table', { name: 'Impuestos por periodo, país y tipo en EUR' })
    expect(byPeriod).toHaveTextContent('enero de 2026')
    expect(byPeriod).not.toHaveTextContent('abril de 2026')
    // El total del mes, a la vista; por país y tipo, al pulsarlo. En papel sale todo (`only-print`).
    const january = within(byPeriod).getByRole('button', { name: 'enero de 2026' })
    expect(january.closest('tr')).toHaveTextContent('115,0020,90135,90')
    const detail = within(byPeriod).getByRole('row', { name: /España.*21/ })
    expect(detail).toHaveClass('only-print')
    await userEvent.click(january)
    expect(detail).not.toHaveClass('only-print')
    expect(screen.getByRole('table', { name: 'Ventas sin impuesto indicado en EUR' }))
      .toHaveTextContent('abril de 2026Francia50,00')
    expect(screen.getByText(/las mismas que en «Hoy»/).parentElement).toHaveTextContent('165,00')
    expect(screen.getByText(/de envíos/)).toHaveTextContent('No se sabe el impuesto de todos ellos')
    expect(screen.getAllByText(/no una declaración/).length).toBeGreaterThan(0)
    expect(screen.getByText(/Los datos llegan hasta el 20\/05\/2026/)).toBeInTheDocument()
  })

  it('se elige el año, el trimestre y cómo se agrupa', async () => {
    const fetch = api()
    renderWithApi(<TaxesPage company={company} />, fetch)
    await screen.findByRole('heading', { name: 'Resumen de impuestos: 2026' })

    await pick('Año', '2025')
    await pick('Periodo', 'Segundo trimestre')
    await userEvent.click(screen.getByRole('button', { name: 'Trimestre' }))

    expect(await screen.findByRole('heading', { name: 'Resumen de impuestos: segundo trimestre de 2025' })).toBeInTheDocument()
    const asked = callsTo(fetch, 'GET /companies/c1/taxes').at(-1)!.url.searchParams
    expect([asked.get('date_from'), asked.get('date_to'), asked.get('granularity')])
      .toEqual(['2025-04-01', '2025-06-30', 'quarter'])

    await pick('Periodo', 'Mayo')
    expect(screen.queryByRole('button', { name: 'Trimestre' })).not.toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/taxes').at(-1)!.url.searchParams.get('granularity')).toBe('month')
  })

  it('sin ventas en el periodo lo dice y no deja imprimir', async () => {
    renderWithApi(<TaxesPage company={company} />, api([]))

    expect(await screen.findByText('No hay ventas confirmadas en este periodo.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Imprimir/ })).toBeDisabled()
  })
})
