/** Qué parte del año enseña el resumen de impuestos: el año entero, un trimestre o un mes. */

import type { Period } from '../panel/period'
import { monthDays } from '../report/month'
import { monthName, MONTHS } from '../targets/months'

export type TaxGranularity = 'month' | 'quarter'

const QUARTERS = ['Primer trimestre', 'Segundo trimestre', 'Tercer trimestre', 'Cuarto trimestre']
const QUARTERS_IN_TEXT = ['primer trimestre', 'segundo trimestre', 'tercer trimestre', 'cuarto trimestre']

export const WHOLE_YEAR = 'todo'

/** Lo que se puede elegir, con su valor en la dirección: «todo», «t1» a «t4» y «01» a «12». */
export const PARTS = {
  quarters: QUARTERS.map((label, i) => ({ id: `t${i + 1}`, label })),
  months: MONTHS.map((label, i) => ({ id: String(i + 1).padStart(2, '0'), label })),
}

export function isPart(part: string | null): part is string {
  return part === WHOLE_YEAR || [...PARTS.quarters, ...PARTS.months].some(({ id }) => id === part)
}

/** Son años y trimestres naturales, los de los impuestos. */
export function partDays(year: string, part: string): Period {
  if (part === WHOLE_YEAR) return { from: `${year}-01-01`, to: `${year}-12-31` }
  if (!part.startsWith('t')) return monthDays(`${year}-${part}`)
  const lastMonth = Number(part.slice(1)) * 3
  return {
    from: `${year}-${String(lastMonth - 2).padStart(2, '0')}-01`,
    to: monthDays(`${year}-${String(lastMonth).padStart(2, '0')}`).to,
  }
}

/** «2026», «primer trimestre de 2026» o «marzo de 2026». */
export function partName(year: string, part: string): string {
  if (part === WHOLE_YEAR) return year
  return periodName(partDays(year, part).from, part.startsWith('t') ? 'quarter' : 'month')
}

/** El nombre del periodo que empieza ese día. */
export function periodName(start: string, granularity: TaxGranularity): string {
  if (granularity === 'month') return monthName(start)
  return `${QUARTERS_IN_TEXT[(Number(start.slice(5, 7)) - 1) / 3]} de ${start.slice(0, 4)}`
}

/** Del último año con datos al primero. */
export function yearsBetween(first: string, last: string): string[] {
  const years = []
  for (let year = Number(last.slice(0, 4)); year >= Number(first.slice(0, 4)); year -= 1) years.push(String(year))
  return years
}
