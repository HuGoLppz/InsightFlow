import { describe, expect, it } from 'vitest'
import { presetPeriod } from './period'

// Online Retail: la primera venta es del 1/12/2010 y la última del 9/12/2011.
const coverage = { first: '2010-12-01', last: '2011-12-09' }

describe('atajos de periodo (D27), contados hasta la última venta', () => {
  it('últimos 30 días: los 30 días que terminan en la última venta', () => {
    expect(presetPeriod('last30', coverage)).toEqual({ from: '2011-11-10', to: '2011-12-09' })
  })

  it('últimos 3 y 12 meses: desde el día siguiente al mismo día de entonces', () => {
    expect(presetPeriod('last3m', coverage)).toEqual({ from: '2011-09-10', to: '2011-12-09' })
    expect(presetPeriod('last12m', coverage)).toEqual({ from: '2010-12-10', to: '2011-12-09' })
  })

  it('si ese mes es más corto, cuenta desde su último día', () => {
    // 3 meses antes del 31/05/2012 sería el 31/02, que no existe: el 29/02 (bisiesto).
    expect(presetPeriod('last3m', { first: '2010-01-01', last: '2012-05-31' }))
      .toEqual({ from: '2012-03-01', to: '2012-05-31' })
  })

  it('todo: de la primera a la última venta', () => {
    expect(presetPeriod('all', coverage)).toEqual({ from: '2010-12-01', to: '2011-12-09' })
  })

  it('cruza el cambio de año y de mes sin desfases de zona horaria', () => {
    expect(presetPeriod('last30', { first: '2020-01-01', last: '2021-01-15' }))
      .toEqual({ from: '2020-12-17', to: '2021-01-15' })
  })
})
