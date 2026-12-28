/** Objetivos de ventas (D89): la tarjeta del panel y la de «Ajustes». */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { parseAmount } from './amounts'
import { TargetCard } from './TargetCard'
import { TargetsCard } from './TargetsCard'

const PROGRESS = 'GET /companies/c1/targets/progress'
const item = { currency: 'EUR', target: '1000.00', net_sales: '450.0000', percent: '45.0',
               remaining: '550.0000', excess: '0' }

describe('el objetivo del mes en el panel', () => {
  it('dice cuánto se lleva, qué parte es y cuánto falta, hasta el último día con ventas', async () => {
    renderWithApi(<TargetCard company={company} />, fakeFetch({
      [PROGRESS]: () => json(200, { month: '2026-11-01', last_day: '2026-11-21', items: [item], places: [] }),
    }))

    expect(await screen.findByRole('heading', { name: 'Objetivo de noviembre de 2026' })).toBeInTheDocument()
    const card = screen.getByRole('region')
    expect(card).toHaveTextContent('450,00 EUR de 1.000,00 EUR')
    expect(card).toHaveTextContent('45,0 % del objetivo')
    expect(card).toHaveTextContent('Faltan 550,00 EUR')
    expect(card).toHaveTextContent('21/11/2026')
  })

  it('al pasar el objetivo, dice por cuánto', async () => {
    renderWithApi(<TargetCard company={company} />, fakeFetch({
      [PROGRESS]: () => json(200, { month: '2026-11-01', last_day: '2026-11-21', items: [
        { ...item, net_sales: '1100', percent: '110.0', remaining: '0', excess: '100' }], places: [] }),
    }))
    expect(await screen.findByRole('region')).toHaveTextContent('Objetivo superado en 100,00 EUR')
  })

  it('enseña el de cada tienda y vendedor, aunque la empresa no tenga (D122)', async () => {
    const place = (scope: string, name: string) => ({ ...item, scope, key: `label:${name}`, name })
    renderWithApi(<TargetCard company={company} />, fakeFetch({
      [PROGRESS]: () => json(200, { month: '2026-11-01', last_day: '2026-11-21', items: [],
                                    places: [...Array.from({ length: 7 }, (_, i) => place('store', `Tienda ${i}`)),
                                             place('seller', 'Ana')] }),
    }))
    const stores = await screen.findByRole('region', { name: 'Por tienda' })
    expect(within(stores).getAllByRole('listitem')).toHaveLength(6)
    await userEvent.click(within(stores).getByRole('button', { name: 'Ver los 7' }))
    expect(within(stores).getAllByRole('listitem')).toHaveLength(7)
    expect(screen.getByRole('region', { name: 'Por vendedor' })).toHaveTextContent('Ana')
    expect(screen.getByRole('progressbar', { name: 'Objetivo de Ana en EUR' })).toBeInTheDocument()
  })

  it('sin objetivo para el mes no enseña nada', async () => {
    const fetch = fakeFetch({ [PROGRESS]: () => json(200, { month: '2026-11-01', last_day: '2026-11-21', items: [], places: [] }) })
    const { container } = renderWithApi(<TargetCard company={company} />, fetch)
    await waitFor(() => expect(callsTo(fetch, PROGRESS)).toHaveLength(1))
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(container).toBeEmptyDOMElement()
  })
})

describe('los objetivos en «Ajustes»', () => {
  const places = [{ scope: 'store', key: 'label:centro', name: 'Centro', has_targets: true },
                  { scope: 'seller', key: 'label:ana', name: 'Ana', has_targets: false }]
  const routes = {
    'GET /companies/c1/targets': () => json(200, {
      year: 2026, currencies: ['EUR', 'GBP'],
      targets: [{ month: 10, currency: 'EUR', amount: '500.00' }, { month: 11, currency: 'GBP', amount: '70.50' }],
      places, totals: [{ currency: 'EUR', company: '500.00', stores: '900.00', sellers: null }],
    }),
    'PUT /companies/c1/targets': () => json(200, { year: 2026, currencies: ['EUR', 'GBP'], targets: [], places, totals: [] }),
  }

  it('enseña el año de los datos y guarda los doce meses de la moneda elegida', async () => {
    const fetch = fakeFetch(routes)
    renderWithApi(<TargetsCard company={company} />, fetch)

    expect(await screen.findByLabelText('Octubre')).toHaveValue('500')
    expect(screen.getByLabelText('Año')).toHaveValue('2026')
    await userEvent.type(screen.getByLabelText('Noviembre'), '1.200,50')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar los objetivos' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Objetivos guardados.')
    const amounts = Array(12).fill(null)
    amounts[9] = '500'
    amounts[10] = '1200.50'
    expect(callsTo(fetch, 'PUT /companies/c1/targets')[0].json).toEqual({ year: 2026, currency: 'EUR', amounts })
  })

  it('con un año que empieza en abril, los meses van desde abril y dicen su año (D114)', async () => {
    const fetch = fakeFetch(routes)
    renderWithApi(<TargetsCard company={{ ...company, year_start_month: 4 }} />, fetch)

    expect(await screen.findByLabelText('Octubre 2026')).toHaveValue('500')
    expect(screen.getByRole('option', { name: '2026-27' })).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Marzo 2027'), '10')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar los objetivos' }))

    await screen.findByRole('status')
    const amounts = Array(12).fill(null)
    amounts[6] = '500'
    amounts[11] = '10'
    expect(callsTo(fetch, 'PUT /companies/c1/targets')[0].json).toEqual({ year: 2026, currency: 'EUR', amounts })
  })

  it('guarda el de una tienda, sin tocar el de la empresa, y dice cuánto suman (D122)', async () => {
    const fetch = fakeFetch(routes)
    renderWithApi(<TargetsCard company={company} />, fetch)
    expect(await screen.findByText(/Los objetivos de la empresa suman/)).toHaveTextContent('Los de las tiendas suman 900,00 EUR.')
    await userEvent.selectOptions(screen.getByLabelText('Objetivo de'), 'Centro (con objetivo)')
    await waitFor(() => expect(callsTo(fetch, 'GET /companies/c1/targets').at(-1)?.url.search)
      .toContain('scope=store&key=label%3Acentro'))
    await userEvent.click(await screen.findByRole('button', { name: 'Guardar los objetivos' }))
    await screen.findByRole('status')
    expect(callsTo(fetch, 'PUT /companies/c1/targets')[0].json)
      .toMatchObject({ year: 2026, currency: 'EUR', scope: 'store', key: 'label:centro' })
  })

  it('cambia de moneda', async () => {
    renderWithApi(<TargetsCard company={company} />, fakeFetch(routes))
    await screen.findByLabelText('Noviembre')
    await userEvent.selectOptions(screen.getByLabelText('Moneda'), 'GBP')
    expect(screen.getByLabelText('Noviembre')).toHaveValue('70,50')
  })

  it('no envía un importe que no se entiende', async () => {
    const fetch = fakeFetch(routes)
    renderWithApi(<TargetsCard company={company} />, fetch)
    await userEvent.type(await screen.findByLabelText('Enero'), 'mil')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar los objetivos' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Enero')
    expect(callsTo(fetch, 'PUT /companies/c1/targets')).toHaveLength(0)
  })
})

describe('cómo se lee un importe escrito', () => {
  it.each([['1200', '1200'], ['1.200', '1200'], ['1.200,5', '1200.5'], ['1200.50', '1200.50'],
           [' 12 000 ', '12000'], ['', null]])('%s → %s', (written, amount) => {
    expect(parseAmount(written)).toBe(amount)
  })

  it.each(['mil', '0', '-5', '1,234', '1.20.000'])('%s no vale', (written) => {
    expect(parseAmount(written)).toBeUndefined()
  })
})
