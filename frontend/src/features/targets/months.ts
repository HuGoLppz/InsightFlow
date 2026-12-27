/** Los meses, por su nombre. Un mes es la fecha de su primer día (2026-11-01). */

import { perLanguage, labels } from '../../i18n'

const named = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'long', year: 'numeric', timeZone: 'UTC' }))

/** «noviembre de 2026». */
export function monthName(isoDate: string): string {
  return named().format(new Date(`${isoDate.slice(0, 7)}-01T00:00:00Z`))
}

const NAMES = labels({
  1: 'Enero', 2: 'Febrero', 3: 'Marzo', 4: 'Abril', 5: 'Mayo', 6: 'Junio', 7: 'Julio', 8: 'Agosto',
  9: 'Septiembre', 10: 'Octubre', 11: 'Noviembre', 12: 'Diciembre',
})

/** Cada nombre sale en el idioma que haya al leerlo. */
export const MONTHS: string[] = Object.defineProperties([] as string[], Object.fromEntries(
  Array.from({ length: 12 }, (_, i) => [i, { get: () => NAMES[(i + 1) as keyof typeof NAMES], enumerable: true }])))

/** Los doce meses del año de la empresa (D114), desde el mes en que empieza. */
export function companyMonths(year: number, startMonth: number): { number: number, label: string }[] {
  return MONTHS.map((_, index) => {
    const number = (startMonth - 1 + index) % 12 + 1
    const name = MONTHS[number - 1]
    // Si el año no empieza en enero, cada mes dice de qué año natural es.
    return { number, label: startMonth === 1 ? name : `${name} ${year + (number < startMonth ? 1 : 0)}` }
  })
}
