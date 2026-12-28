/** Vistas guardadas (D103). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { usePeriod } from '../panel/usePeriod'
import { DIMENSIONS } from '../origins/dimensions'
import { SavedViews } from './SavedViews'
import { SCREENS, viewAddress } from './screens'
import type { SavedView } from '../../api/types'

const URL_ = '/companies/c1/saved-views'
const view = {
  id: 'v1', name: 'Francia', screen: 'products', params: { periodo: 'last3m', pais: 'FR' },
  shared: true, mine: false, owner_name: 'Ana', can_delete: false,
}

function Screen() {
  const { search, pathname } = useLocation()
  const period = usePeriod({ first: '2026-01-01', last: '2026-03-31' })
  return (
    <>
      <SavedViews company={company} screen="panel" period={period} />
      <p data-testid="address">{pathname + search}</p>
    </>
  )
}

describe('vistas guardadas', () => {
  it('guarda los filtros de la pantalla, sin lo que no conoce, con el periodo relativo', async () => {
    const fetch = fakeFetch({ [`GET ${URL_}`]: () => json(200, []), [`POST ${URL_}`]: () => json(201, { ...view, name: 'Mía' }) })
    renderWithApi(<Screen />, fetch, { route: '/?pais=FR&comparar=anual&otra=https://example.com' })

    await userEvent.click(screen.getByRole('button', { name: 'Vistas guardadas' }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar vista' }))
    await userEvent.type(screen.getByLabelText('Nombre'), 'Mía')
    expect(screen.queryByText(/Si sales de la empresa/)).not.toBeInTheDocument()
    await userEvent.click(screen.getByLabelText('Compartir con la empresa'))
    expect(screen.getByText(/Si sales de la empresa/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Guardar' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Vista «Mía» guardada')
    expect(callsTo(fetch, `POST ${URL_}`)[0].json).toEqual({
      name: 'Mía', shared: true, screen: 'panel',
      params: { pais: 'FR', comparar: 'anual', periodo: 'thisMonth' },
    })
  })

  it('abre la pantalla de la vista con sus filtros, y la de otra persona no se cambia', async () => {
    const fetch = fakeFetch({ [`GET ${URL_}`]: () => json(200, [view]) })
    renderWithApi(<Screen />, fetch)

    await userEvent.click(screen.getByRole('button', { name: 'Vistas guardadas' }))
    const item = await screen.findByRole('listitem', { name: 'Francia' })
    expect(item).toHaveTextContent('Productos · Compartida por Ana')
    expect(within(item).queryByRole('button', { name: /Borrar|Cambiar/ })).not.toBeInTheDocument()
    await userEvent.click(within(item).getByRole('button', { name: /Francia/ }))

    await waitFor(() => expect(screen.getByTestId('address'))
      .toHaveTextContent('/empresas/c1/productos?periodo=last3m&pais=FR'))
  })

  it('borra una vista propia después de confirmarlo', async () => {
    const fetch = fakeFetch({
      [`GET ${URL_}`]: () => json(200, [{ ...view, mine: true, can_delete: true }]),
      [`DELETE ${URL_}/v1`]: () => new Response(null, { status: 204 }),
    })
    renderWithApi(<Screen />, fetch)

    await userEvent.click(screen.getByRole('button', { name: 'Vistas guardadas' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Borrar «Francia»' }))
    await userEvent.click(screen.getByRole('button', { name: 'Borrar la vista' }))

    await waitFor(() => expect(callsTo(fetch, `DELETE ${URL_}/v1`)).toHaveLength(1))
  })
})

it.each([
  ['products', { pais: 'FR', comparar: 'auto' }, '/productos?pais=FR'],
  ['products', { pais: 'FR' }, '/productos?pais=FR&comparar=nada'],
  ['panel', { pais: 'FR' }, '?pais=FR&comparar=anterior'],
  ['schedule', { pais: 'FR' }, '/ventas/horarios?pais=FR'],
  ['report', { agrupar: 'store' }, '/informes?agrupar=store'],
] as const)('una vista de «%s» con %j abre %s: sin decirlo, compara como cuando se guardó (D130)', (screen, params, address) => {
  expect(viewAddress(company, { ...view, screen, params } as unknown as SavedView)).toBe(`/empresas/c1${address}`)
})

it.each(DIMENSIONS.map(({ param }) => param))('ninguna pantalla pierde el filtro «%s» al guardarse', (param) => {
  for (const { params } of Object.values(SCREENS)) expect(params).toContain(param)
})
