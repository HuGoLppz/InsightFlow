/** Con qué se compara si nadie elige nada (D125). */

import { describe, expect, it } from 'vitest'
import { previousPeriod, sameDaysMonthBefore, yearBefore } from '../panel/period'
import { usualComparison } from './useComparison'

const month = { from: '2026-12-01', to: '2026-12-20' }

describe('las otras fechas', () => {
  it('un año antes, los mismos días; el 29 de febrero pasa al 28', () => {
    expect(yearBefore(month)).toEqual({ from: '2025-12-01', to: '2025-12-20' })
    expect(yearBefore({ from: '2024-02-01', to: '2024-02-29' })).toEqual({ from: '2023-02-01', to: '2023-02-28' })
  })

  it('el periodo anterior dura lo mismo y acaba el día de antes', () => {
    expect(previousPeriod(month)).toEqual({ from: '2026-11-11', to: '2026-11-30' })
  })

  it('los mismos días del mes anterior, sin pasarse de su último día', () => {
    expect(sameDaysMonthBefore(month)).toEqual({ from: '2026-11-01', to: '2026-11-20' })
    expect(sameDaysMonthBefore({ from: '2026-03-01', to: '2026-03-31' })).toEqual({ from: '2026-02-01', to: '2026-02-28' })
  })
})

describe('la comparación de siempre', () => {
  it('con ventas de hace un año, los mismos días de entonces', () => {
    expect(usualComparison(month, '2025-12-01')).toEqual({ comparison: 'year' })
  })

  it('sin ellas y en un mes, los mismos días del mes anterior', () => {
    expect(usualComparison(month, '2025-12-02'))
      .toEqual({ comparison: 'custom', other: { from: '2026-11-01', to: '2026-11-20' } })
  })

  it('sin ellas y en otro periodo, el anterior', () => {
    expect(usualComparison({ from: '2026-10-05', to: '2026-12-20' }, '2026-01-01')).toEqual({ comparison: 'previous' })
  })
})
