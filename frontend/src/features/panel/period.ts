/**
 * Periodos del panel (D27): los atajos se cuentan hasta el último día con ventas
 * confirmadas, no hasta hoy, porque los datos pueden ser antiguos.
 *
 * Las fechas son días sin hora (2011-12-09) en la zona de la empresa: se calculan
 * en UTC solo para no depender de la zona horaria del navegador.
 */

import { options } from '../../i18n'

export type Period = { from: string, to: string }
export type Preset = 'last30' | 'last3m' | 'last12m' | 'all' | 'thisMonth' | 'lastMonth' | 'thisYear'

/** Con `last`, «Últimos» delante. */
export const PRESETS = options<{ id: Preset, last: boolean, label: string }, 'label'>([
  { id: 'thisMonth', last: false, label: 'Este mes' },
  { id: 'lastMonth', last: false, label: 'Mes pasado' },
  { id: 'last30', last: true, label: '30 días' },
  { id: 'last3m', last: true, label: '3 meses' },
  { id: 'last12m', last: true, label: '12 meses' },
  { id: 'thisYear', last: false, label: 'Este año' },
  { id: 'all', last: false, label: 'Todo' },
], 'label')

/**
 * El periodo con el que se abre una pantalla si la dirección lo lleva (una vista guardada,
 * D103): `periodo=last30` sigue siendo relativo; `desde` y `hasta` son fechas fijas.
 */
export function periodFromAddress(params: URLSearchParams): Preset | Period | null {
  const preset = PRESETS.find(({ id }) => id === params.get('periodo'))
  if (preset) return preset.id
  const from = params.get('desde') ?? ''
  const to = params.get('hasta') ?? ''
  const day = /^\d{4}-\d{2}-\d{2}$/
  return day.test(from) && day.test(to) && from <= to ? { from, to } : null
}

/** Los mismos días de un año antes; el 29 de febrero, el 28. */
export function yearBefore({ from, to }: Period): Period {
  return { from: addMonths(from, -12), to: addMonths(to, -12) }
}

/** El periodo que acaba el día de antes y dura lo mismo. */
export function previousPeriod({ from, to }: Period): Period {
  return { from: addDays(from, -(daysBetween(from, to) + 1)), to: addDays(from, -1) }
}

/** Los mismos días del mes anterior. */
export function sameDaysMonthBefore({ from, to }: Period): Period {
  return { from: addMonths(from, -1), to: addMonths(to, -1) }
}

export type Granularity = 'day' | 'week' | 'month'

export const GRANULARITIES = options<{ id: Granularity, label: string }, 'label'>([
  { id: 'day', label: 'Día' },
  { id: 'week', label: 'Semana' },
  { id: 'month', label: 'Mes' },
], 'label')

/** Cuántos días tiene, con el primero y el último. */
export const daysIn = ({ from, to }: Period): number => daysBetween(from, to) + 1

/** T30: hasta 31 días, por día; hasta 183, por semana; más largo, por mes. */
export function autoGranularity(period: Period): Granularity {
  const days = daysIn(period)
  if (days <= 31) return 'day'
  if (days <= 183) return 'week'
  return 'month'
}

/**
 * Si la semana (desde el día que elija la empresa) o el mes que empieza en `start` se sale del
 * periodo: entonces su columna solo suma una parte de él.
 */
export function isPartial(start: string, granularity: Granularity, period: Period): boolean {
  if (granularity === 'day') return false
  return start < period.from || bucketEnd(start, granularity) > period.to
}

/** El último día de la columna que empieza en `start`. */
export function bucketEnd(start: string, granularity: Granularity): string {
  if (granularity === 'day') return start
  return granularity === 'week' ? addDays(start, 6) : addDays(addMonths(start, 1), -1)
}

function daysBetween(from: string, to: string): number {
  return Math.round((parse(to).getTime() - parse(from).getTime()) / 86_400_000)
}

/**
 * El año propio de la empresa (D114) se llama por el año natural en el que empieza; si no
 * empieza en enero, «2026-27».
 */
export function yearLabel(year: number, startMonth: number): string {
  return startMonth === 1 ? String(year) : `${year}-${String((year + 1) % 100).padStart(2, '0')}`
}

/** El año de la empresa en el que cae un día. */
export function companyYear(isoDate: string, startMonth: number): number {
  const year = Number(isoDate.slice(0, 4))
  return Number(isoDate.slice(5, 7)) >= startMonth ? year : year - 1
}

/** `yearStart`: el mes en que empieza el año de la empresa (1, enero). */
export function presetPeriod(preset: Preset, coverage: { first: string, last: string }, yearStart = 1): Period {
  const last = coverage.last
  switch (preset) {
    case 'last30': return { from: addDays(last, -29), to: last }
    case 'last3m': return { from: addDays(addMonths(last, -3), 1), to: last }
    case 'last12m': return { from: addDays(addMonths(last, -12), 1), to: last }
    case 'all': return { from: coverage.first, to: last }
    // D86: el mes y el año del último día con ventas, no los de hoy.
    case 'thisMonth': return { from: `${last.slice(0, 7)}-01`, to: last }
    case 'lastMonth': {
      const end = addDays(`${last.slice(0, 7)}-01`, -1)
      return { from: `${end.slice(0, 7)}-01`, to: end }
    }
    case 'thisYear': {
      const start = `${companyYear(last, yearStart)}-${String(yearStart).padStart(2, '0')}-01`
      return { from: start, to: last }
    }
  }
}

function parse(isoDate: string): Date {
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day))
}

function format(date: Date): string {
  return date.toISOString().slice(0, 10)
}

function addDays(isoDate: string, days: number): string {
  const date = parse(isoDate)
  date.setUTCDate(date.getUTCDate() + days)
  return format(date)
}

/** El mismo día n meses antes o después; si ese mes es más corto, su último día. */
function addMonths(isoDate: string, months: number): string {
  const date = parse(isoDate)
  const day = date.getUTCDate()
  date.setUTCDate(1)
  date.setUTCMonth(date.getUTCMonth() + months)
  const lastOfMonth = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + 1, 0)).getUTCDate()
  date.setUTCDate(Math.min(day, lastOfMonth))
  return format(date)
}
