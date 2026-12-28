/** Lo que pide un informe, como va en la dirección de la página y en un informe guardado. */

import type { ReportQuery } from '../../api/client'
import type { ReportTemplate } from '../../api/types'

export type Definition = {
  groups: string[]
  figures: string[]
  sort?: string
  direction?: 'asc' | 'desc'
  rows?: number
}

/** El orden por la diferencia de una cifra (D120), como lo llama la API. */
export const changeOf = (figure: string) => `change_${figure}`

export function fromAddress(params: URLSearchParams): Definition | null {
  const groups = (params.get('agrupar') ?? '').split(',').filter(Boolean)
  const figures = (params.get('columnas') ?? '').split(',').filter(Boolean)
  if (groups.length === 0 || figures.length === 0) return null
  const [sort, way] = (params.get('orden') ?? '').split('.')
  return {
    groups, figures, sort: sort || undefined, rows: Number(params.get('filas')) || undefined,
    direction: way === 'asc' || way === 'desc' ? way : undefined,
  }
}

/** Los parámetros de la dirección que dicen este informe; los demás no se tocan. */
export function toAddress(definition: Definition, previous?: URLSearchParams): URLSearchParams {
  const params = new URLSearchParams(previous)
  const { groups, figures, sort, direction, rows } = definition
  params.set('agrupar', groups.join(','))
  params.set('columnas', figures.join(','))
  if (sort) params.set('orden', direction ? `${sort}.${direction}` : sort)
  else params.delete('orden')
  if (rows) params.set('filas', String(rows))
  else params.delete('filas')
  return params
}

export function toQuery({ groups, figures, sort, direction, rows }: Definition): ReportQuery {
  return { group: groups, figure: figures, sort, direction, rows }
}

export function templateAddress(template: ReportTemplate): URLSearchParams {
  const params = toAddress({
    groups: template.groups, figures: template.figures, sort: template.sort,
    direction: template.direction as 'asc' | 'desc', rows: template.rows ?? undefined,
  })
  params.set('informe', template.id)
  params.set('periodo', template.period)
  return params
}
