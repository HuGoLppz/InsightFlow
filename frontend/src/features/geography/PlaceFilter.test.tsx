/** Filtro por país y región (InsightFlow.md §7.3, D67) en el panel, «Clientes» y «Productos». */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company, countriesFor, regionsFor } from '../../test/fixtures'
import '../../test/charts'
import { renderWithApi } from '../../test/render'
import { openFilters } from '../../test/filters'
import { CustomersPage } from '../customers/CustomersPage'
import { PanelPage } from '../panel/PanelPage'
import { ProductsPage } from '../products/ProductsPage'

const empty = (call: Call) => json(200, {
  timezone: 'Europe/Madrid', definitions: {}, by_currency: [], series: [],
  date_from: call.url.searchParams.get('date_from'), date_to: call.url.searchParams.get('date_to'),
  granularity: 'day', previous: null, changes: null, comparison_unavailable_reason: null,
  current: { date_from: '2011-11-10', date_to: '2011-12-09', by_currency: [] },
})

const PATHS = {
  panel: ['indicators', 'indicators/evolution'],
  clientes: ['rfm'],
  productos: ['products/summary'],
}

function routes() {
  return fakeFetch({
    'GET /companies/c1/indicators/coverage': () => json(200, {
      timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }),
    'GET /companies/c1/imports': () => json(200, { items: [], next_cursor: null }),
    'GET /companies/c1/countries': countriesFor,
    'GET /companies/c1/regions': regionsFor,
    'GET /companies/c1/new-customers': empty,
    ...Object.fromEntries(Object.values(PATHS).flat().map((path) => [`GET /companies/c1/${path}`, empty])),
  })
}

function Address() {
  return <output aria-label="dirección">{useLocation().search}</output>
}

const pages = { panel: PanelPage, clientes: CustomersPage, productos: ProductsPage }

/** El lugar de la última petición a una ruta. */
function placeOf(fetch: ReturnType<typeof routes>, path: string) {
  const asked = callsTo(fetch, `GET /companies/c1/${path}`).at(-1)!.url.searchParams
  return [asked.get('country'), asked.get('region')]
}

it('«Comportamiento», de «Clientes», también pide lo de ese lugar', async () => {
  const fetch = routes()
  renderWithApi(<CustomersPage company={company} />, fetch, { route: '/?ver=comportamiento&pais=ES&region=label%3Amadrid' })
  await waitFor(() => expect(placeOf(fetch, 'new-customers')).toEqual(['ES', 'label:madrid']))
})

describe.each(Object.keys(pages) as (keyof typeof pages)[])('filtro por lugar en %s', (name) => {
  const Page = pages[name]

  it('elige país y región, y lo pide todo de ese lugar', async () => {
    const fetch = routes()
    renderWithApi(<><Page company={company} /><Address /></>, fetch)

    await openFilters()
    await screen.findByRole('option', { name: 'España' })
    expect(screen.queryByLabelText('Región')).not.toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('País'), 'España')
    await screen.findByRole('option', { name: 'Madrid' })
    await userEvent.selectOptions(screen.getByLabelText('Región'), 'Madrid')

    for (const path of PATHS[name]) {
      await waitFor(() => expect(placeOf(fetch, path)).toEqual(['ES', 'label:madrid']))
    }
    expect(await screen.findByText(/Solo Madrid \(España\)/)).toBeInTheDocument()
    expect(screen.getByText('No hay ventas confirmadas de este lugar en el periodo.')).toBeInTheDocument()
    expect(screen.getByLabelText('dirección')).toHaveTextContent('?pais=ES&region=label%3Amadrid')
  })

  it('al cambiar de país quita la región, y sin regiones no la ofrece', async () => {
    const fetch = routes()
    renderWithApi(<Page company={company} />, fetch, { route: '/?pais=ES&region=label:madrid' })
    await openFilters()
    await screen.findByRole('option', { name: 'Francia' })
    expect(screen.getByLabelText('Región')).toHaveDisplayValue('Madrid')

    await userEvent.selectOptions(screen.getByLabelText('País'), 'Francia')

    for (const path of PATHS[name]) {
      await waitFor(() => expect(placeOf(fetch, path)).toEqual(['FR', null]))
    }
    expect(screen.queryByLabelText('Región')).not.toBeInTheDocument()
  })

  it('cada filtro puesto tiene su botón para quitarlo, que quita solo ese', async () => {
    renderWithApi(<><Page company={company} /><Address /></>, routes(), { route: '/?pais=ES&region=label:madrid' })
    const chips = await screen.findByRole('list', { name: 'Filtros puestos' })
    await userEvent.click(await within(chips).findByRole('button', { name: 'Quitar el filtro «Madrid (España)»' }))
    expect(screen.getByLabelText('dirección')).toHaveTextContent(/^\?pais=ES$/)
    await userEvent.click(await screen.findByRole('button', { name: 'Quitar el filtro «España»' }))
    expect(screen.getByLabelText('dirección')).toBeEmptyDOMElement()
    expect(screen.queryByRole('list', { name: 'Filtros puestos' })).not.toBeInTheDocument()
  })
})
