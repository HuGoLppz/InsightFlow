/** Los meses del informe («2026-11») y sus fechas. Sin zonas horarias: los días ya las llevan. */

/** El día 1 y el último del mes. */
export function monthDays(month: string): { from: string, to: string } {
  const [year, number] = month.split('-').map(Number)
  const last = new Date(Date.UTC(year, number, 0)).getUTCDate()
  return { from: `${month}-01`, to: `${month}-${String(last).padStart(2, '0')}` }
}

export function addMonths(month: string, count: number): string {
  const [year, number] = month.split('-').map(Number)
  return new Date(Date.UTC(year, number - 1 + count, 1)).toISOString().slice(0, 7)
}

/** El último mes completo con datos; si no hay ninguno, el último con datos. */
export function defaultMonth(first: string, last: string): string {
  const month = last.slice(0, 7)
  const previous = addMonths(month, -1)
  return last === monthDays(month).to || previous < first.slice(0, 7) ? month : previous
}

/** Del último mes con datos al primero. */
export function monthsBetween(first: string, last: string): string[] {
  const months = []
  for (let month = last.slice(0, 7); month >= first.slice(0, 7); month = addMonths(month, -1)) months.push(month)
  return months
}
