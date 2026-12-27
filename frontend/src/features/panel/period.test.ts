import { describe, expect, it } from 'vitest'
import { periodFromAddress, autoGranularity, isPartial, presetPeriod, companyYear, yearLabel } from './period'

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

describe('agrupación automática de la evolución (T30)', () => {
  it('hasta 31 días, por día; hasta 183, por semana; más, por mes', () => {
    expect(autoGranularity({ from: '2011-01-01', to: '2011-01-31' })).toBe('day')     // 31 días
    expect(autoGranularity({ from: '2011-01-01', to: '2011-02-01' })).toBe('week')    // 32
    expect(autoGranularity({ from: '2011-01-01', to: '2011-07-02' })).toBe('week')    // 183
    expect(autoGranularity({ from: '2011-01-01', to: '2011-07-03' })).toBe('month')   // 184
  })
})

describe('periodos incompletos', () => {
  const period = { from: '2011-11-10', to: '2011-12-09' }

  it('una semana o un mes que empieza antes o acaba después del periodo está incompleto', () => {
    expect(isPartial('2011-11-07', 'week', period)).toBe(true)     // lunes 7, antes del 10
    expect(isPartial('2011-11-14', 'week', period)).toBe(false)    // del 14 al 20
    expect(isPartial('2011-12-05', 'week', period)).toBe(true)     // acaba el 11, después del 9
    expect(isPartial('2011-11-01', 'month', period)).toBe(true)
    expect(isPartial('2011-11-01', 'month', { from: '2011-11-01', to: '2011-11-30' })).toBe(false)
  })

  it('un día nunca está incompleto', () => {
    expect(isPartial('2011-11-10', 'day', period)).toBe(false)
  })

  it('este mes, el mes pasado y este año, contados desde la última venta (D86)', () => {
    expect(presetPeriod('thisMonth', coverage)).toEqual({ from: '2011-12-01', to: '2011-12-09' })
    expect(presetPeriod('lastMonth', coverage)).toEqual({ from: '2011-11-01', to: '2011-11-30' })
    expect(presetPeriod('thisYear', coverage)).toEqual({ from: '2011-01-01', to: '2011-12-09' })
  })

  it('el mes pasado de una última venta en enero es diciembre del año anterior, y febrero bisiesto entero', () => {
    expect(presetPeriod('lastMonth', { first: '2010-01-01', last: '2012-01-31' }))
      .toEqual({ from: '2011-12-01', to: '2011-12-31' })
    expect(presetPeriod('lastMonth', { first: '2010-01-01', last: '2012-03-31' }))
      .toEqual({ from: '2012-02-01', to: '2012-02-29' })
  })
})

describe('el periodo que llega en la dirección (D103)', () => {
  it('un atajo sigue siendo relativo y unas fechas, fijas', () => {
    expect(periodFromAddress(new URLSearchParams('periodo=last30&desde=2026-01-01&hasta=2026-01-31'))).toBe('last30')
    expect(periodFromAddress(new URLSearchParams('desde=2026-01-01&hasta=2026-01-31')))
      .toEqual({ from: '2026-01-01', to: '2026-01-31' })
    expect(periodFromAddress(new URLSearchParams('periodo=ayer&desde=2026-02-01&hasta=2026-01-31'))).toBeNull()
  })
})

describe('el año propio de la empresa (D114)', () => {
  const coverage = { first: '2025-01-10', last: '2027-02-15' }

  it('«Este año» empieza el día 1 del mes elegido', () => {
    expect(presetPeriod('thisYear', coverage, 4)).toEqual({ from: '2026-04-01', to: '2027-02-15' })
    expect(presetPeriod('thisYear', coverage, 2)).toEqual({ from: '2027-02-01', to: '2027-02-15' })
    expect(presetPeriod('thisYear', coverage)).toEqual({ from: '2027-01-01', to: '2027-02-15' })
  })

  it('un año que no empieza en enero se escribe «2026-27»', () => {
    expect(yearLabel(2026, 1)).toBe('2026')
    expect(yearLabel(2026, 4)).toBe('2026-27')
    expect(yearLabel(2099, 4)).toBe('2099-00')
    expect(companyYear('2027-02-15', 4)).toBe(2026)
  })
})
