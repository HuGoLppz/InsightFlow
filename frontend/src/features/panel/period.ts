/**
 * Periodos del panel (D27): los atajos se cuentan hasta el último día con ventas
 * confirmadas, no hasta hoy, porque los datos pueden ser antiguos.
 *
 * Las fechas son días sin hora (2011-12-09) en la zona de la empresa: se calculan
 * en UTC solo para no depender de la zona horaria del navegador.
 */

export type Period = { from: string, to: string }
export type Preset = 'last30' | 'last3m' | 'last12m' | 'all'

export const PRESETS: { id: Preset, label: string }[] = [
  { id: 'last30', label: 'Últimos 30 días' },
  { id: 'last3m', label: 'Últimos 3 meses' },
  { id: 'last12m', label: 'Últimos 12 meses' },
  { id: 'all', label: 'Todo' },
]

export function presetPeriod(preset: Preset, coverage: { first: string, last: string }): Period {
  const last = coverage.last
  switch (preset) {
    case 'last30': return { from: addDays(last, -29), to: last }
    case 'last3m': return { from: addDays(addMonths(last, -3), 1), to: last }
    case 'last12m': return { from: addDays(addMonths(last, -12), 1), to: last }
    case 'all': return { from: coverage.first, to: last }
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
