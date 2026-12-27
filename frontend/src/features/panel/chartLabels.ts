/** Etiquetas de los periodos de los gráficos de evolución: «dic 2010», «Semana del 06/12/2010». */

import { formatDate } from '../../format'
import { bucketEnd, type Granularity } from './period'
import { perLanguage, t } from '../../i18n'

// Las fechas de los periodos son días sin hora: se formatean en UTC para no
// depender de la zona horaria del navegador.
const monthShort = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'short', year: 'numeric', timeZone: 'UTC' }))
const monthLong = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'long', year: 'numeric', timeZone: 'UTC' }))

function utc(isoDate: string): Date {
  return new Date(`${isoDate}T00:00:00Z`)
}

export function shortLabel(start: string, granularity: Granularity): string {
  if (granularity === 'month') return monthShort().format(utc(start)).replace('.', '')
  return formatDate(start).slice(0, 5)                 // dd/mm
}

export function longLabel(start: string, granularity: Granularity): string {
  if (granularity === 'month') return monthLong().format(utc(start))
  if (granularity === 'week') {
    return t('Semana del {start} al {end}', { start: formatDate(start), end: formatDate(bucketEnd(start, 'week')) })
  }
  return formatDate(start)
}

/** Un importe del eje, abreviado: «12,5 mil». Solo para el dibujo. */
const compact = perLanguage((which) => new Intl.NumberFormat(which, { notation: 'compact', maximumFractionDigits: 1 }))

export function compactAmount(value: number): string {
  return compact().format(value)
}
