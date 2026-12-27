/** Los meses, por su nombre. Un mes es la fecha de su primer día (2026-11-01). */

import { perLanguage } from '../../i18n'

const named = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'long', year: 'numeric', timeZone: 'UTC' }))

/** «noviembre de 2026». */
export function monthName(isoDate: string): string {
  return named().format(new Date(`${isoDate.slice(0, 7)}-01T00:00:00Z`))
}

export const MONTHS = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto',
                       'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']

/** Los doce meses del año de la empresa (D114), desde el mes en que empieza. */
export function companyMonths(year: number, startMonth: number): { number: number, label: string }[] {
  return MONTHS.map((_, index) => {
    const number = (startMonth - 1 + index) % 12 + 1
    const name = MONTHS[number - 1]
    // Si el año no empieza en enero, cada mes dice de qué año natural es.
    return { number, label: startMonth === 1 ? name : `${name} ${year + (number < startMonth ? 1 : 0)}` }
  })
}
