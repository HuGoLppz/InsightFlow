/** La barra de filtros de las pantallas de análisis, según el tamaño de la pantalla (T51). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { fakeFetch, json } from '../../test/fakeApi'
import { openPeriod } from '../../test/filters'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { setScreen } from '../../test/screen'
import type { ComparisonState } from '../filters/useComparison'
import type { Place } from '../geography/usePlace'
import { SegmentedField } from '../../components/SegmentedField'
import { FilterBar } from './FilterBar'
import type { PeriodState } from './usePeriod'

const views = [{ id: 'a', label: 'Productos' }, { id: 'b', label: 'Categorías' }] as const

const values = { dimensions: [{ dimension: 'store', values: [{ key: 'label:centro', name: 'Centro' }] }] }

function show(place: Place = {}) {
  const choosePreset = vi.fn()
  const choosePlace = vi.fn()
  const state = {
    selection: { preset: 'last30' }, period: { from: '2011-11-10', to: '2011-12-09' }, choosePreset, chooseDates: vi.fn(),
    coverage: { first: '2010-12-01', last: '2011-12-09' }, yearStart: 1,
  } as unknown as PeriodState
  const comparison: ComparisonState = { comparison: 'year', usual: true, period: state.period, query: {}, choose: vi.fn() }
  renderWithApi(
    <FilterBar company={company} state={state} comparison={comparison} place={[place, choosePlace]}
               view={<SegmentedField label="Ver por" options={views} value="a" onChange={() => {}} />} />,
    fakeFetch({ 'GET /companies/c1/origins/values': () => json(200, values) }))
  return { choosePreset, choosePlace, bar: screen.getByRole('region', { name: 'Filtros' }) }
}

describe('barra de filtros', () => {
  it('dice en una línea el periodo, con qué se compara y lo filtrado, y cada cosa se cambia ahí', async () => {
    const { bar, choosePreset } = show({ store: 'label:centro' } as Place)
    expect(within(bar).getByRole('button', { name: /Periodo:\s*10\snov.*9\sdic\s2011/ })).toBeInTheDocument()
    expect(within(bar).getByRole('button', { name: 'Frente al año anterior' })).toBeInTheDocument()
    expect(await within(bar).findByRole('button', { name: 'Quitar el filtro «Tienda: Centro»' })).toBeInTheDocument()
    expect(within(bar).getByRole('link', { name: 'Datos hasta el 09/12/2011' })).toHaveAttribute('href', '/empresas/c1/datos/cargas')
    expect(within(bar).queryByLabelText('Desde')).not.toBeInTheDocument()
    // «Ver por» cambia la pantalla entera: no va con los filtros.
    expect(within(bar).queryByRole('group', { name: 'Ver por' })).not.toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Ver por' })).toBeInTheDocument()

    const menu = await openPeriod()
    expect(within(menu).getByLabelText('Desde')).toHaveValue('2011-11-10')
    expect(menu).toHaveTextContent('Hay ventas confirmadas del 01/12/2010 al 09/12/2011.')
    await userEvent.click(within(menu).getByRole('button', { name: 'Últimos 3 meses' }))
    expect(choosePreset).toHaveBeenCalledWith('last3m')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(within(bar).getByRole('button', { name: /^Periodo:/ })).toHaveFocus()
  })

  it('un menú se cierra con Escape, que devuelve el foco, y al tocar fuera', async () => {
    const { bar } = show()
    await openPeriod()
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(within(bar).getByRole('button', { name: /^Periodo:/ })).toHaveFocus()

    await openPeriod()
    await userEvent.click(document.body)
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('en un móvil quedan dos botones, y sus paneles siguen abiertos hasta «Ver resultados»', async () => {
    setScreen('phone')
    const { bar, choosePreset, choosePlace } = show({ store: 'label:centro' } as Place)
    expect(within(bar).queryByRole('button', { name: /^Frente/ })).not.toBeInTheDocument()

    const period = await openPeriod()
    expect(within(period).getByRole('group', { name: 'Comparar con' })).toBeInTheDocument()
    await userEvent.click(within(period).getByRole('button', { name: 'Últimos 3 meses' }))
    expect(choosePreset).toHaveBeenCalledWith('last3m')
    await userEvent.click(within(period).getByRole('button', { name: 'Ver resultados' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await userEvent.click(within(bar).getByRole('button', { name: 'Filtros (1)' }))
    const filters = screen.getByRole('dialog', { name: 'Filtrar' })
    await userEvent.click(await within(filters).findByRole('button', { name: 'Quitar el filtro «Tienda: Centro»' }))
    expect(choosePlace).toHaveBeenCalledWith({ store: undefined })
  })
})
