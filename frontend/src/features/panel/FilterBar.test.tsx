/** La barra de filtros de las pantallas de análisis, según el tamaño de la pantalla (T51). */

import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { setScreen } from '../../test/screen'
import { SegmentedField } from '../../components/SegmentedField'
import { FilterBar } from './FilterBar'
import type { PeriodState } from './usePeriod'

const views = [{ id: 'a', label: 'Productos' }, { id: 'b', label: 'Categorías' }] as const

function show() {
  const choosePreset = vi.fn()
  const state = {
    selection: { preset: 'last30' }, period: { from: '2011-11-10', to: '2011-12-09' },
    draft: { from: '2011-11-10', to: '2011-12-09' }, setDraft: vi.fn(), applyDraft: vi.fn(), choosePreset,
    coverage: { first: '2010-12-01', last: '2011-12-09' },
  } as unknown as PeriodState
  render(
    <FilterBar state={state} view={<SegmentedField label="Ver por" options={views} value="a" onChange={() => {}} />}>
      <label>País<select /></label>
    </FilterBar>,
  )
  return { choosePreset, bar: screen.getByRole('region', { name: 'Filtros' }) }
}

describe('barra de filtros', () => {
  it('en un ordenador está todo a la vista', () => {
    const { bar } = show()
    expect(within(bar).queryByText('Fechas y más filtros')).not.toBeInTheDocument()
    expect(within(bar).getByLabelText('Desde')).toHaveValue('2011-11-10')
    expect(within(bar).getByLabelText('País')).toBeInTheDocument()
    expect(bar).toHaveTextContent('Hay ventas confirmadas del 01/12/2010 al 09/12/2011.')
  })

  it('en un móvil deja a la vista los atajos y «Ver por», y pliega las fechas y el resto', async () => {
    setScreen('phone')
    const { bar, choosePreset } = show()
    const more = within(bar).getByText('Fechas y más filtros').closest('details')!
    expect(more).not.toHaveAttribute('open')
    expect(more).toContainElement(within(bar).getByLabelText('Desde'))
    expect(more).toContainElement(within(bar).getByLabelText('País'))
    expect(more).not.toContainElement(within(bar).getByRole('group', { name: 'Ver por' }))

    await userEvent.click(within(bar).getByRole('button', { name: 'Últimos 3 meses' }))
    expect(choosePreset).toHaveBeenCalledWith('last3m')
  })
})
