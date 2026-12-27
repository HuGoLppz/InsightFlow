/**
 * El orden de una lista (T55): por qué columna y en qué sentido. Va en la dirección de la
 * página (`orden=units` u `orden=units.asc`; el sentido natural de la columna no se escribe).
 */

import { useSearchParams } from 'react-router'
import { compareText } from '../format'
import { t } from '../i18n'

export type Direction = 'asc' | 'desc'

export type SortOption<Id extends string> = {
  id: Id
  /** El de la columna. */
  label: string
  /** Como se dice en el título de la tabla: «de más a menos ventas netas». */
  noun: string
  type: 'number' | 'text' | 'date'
  /** El sentido con el que se empieza, si no es el de su tipo. */
  first?: Direction
}

export type Sort<Id extends string> = {
  options: readonly SortOption<Id>[]
  order: Id
  direction: Direction
  option: SortOption<Id>
  caption: string
  choose: (order: Id) => void
  flip: () => void
}

/** Las cifras y las fechas, de más a menos; el texto, de la A a la Z. */
const natural = <Id extends string>(option: SortOption<Id>): Direction =>
  option.first ?? (option.type === 'text' ? 'asc' : 'desc')

export function useSort<Id extends string>(param: string, options: readonly SortOption<Id>[],
                                           initial: Id): Sort<Id> {
  const [params, setParams] = useSearchParams()
  const [id, way] = (params.get(param) ?? '').split('.')
  const asked = options.find((o) => o.id === id)
  const option = asked ?? options.find((o) => o.id === initial) ?? options[0]
  const direction: Direction = asked && (way === 'asc' || way === 'desc') ? way : natural(option)

  function write(next: SortOption<Id>, towards: Direction) {
    setParams((old) => {
      const result = new URLSearchParams(old)
      const usual = towards === natural(next)
      if (usual && next.id === initial) result.delete(param)
      else result.set(param, usual ? next.id : `${next.id}.${towards}`)
      return result
    })
  }

  return {
    options, order: option.id, direction, option, caption: caption(option, direction),
    choose(order) {
      const next = options.find((o) => o.id === order)!
      write(next, natural(next))
    },
    flip: () => write(option, direction === 'asc' ? 'desc' : 'asc'),
  }
}

function caption<Id extends string>({ type, noun }: SortOption<Id>, direction: Direction): string {
  if (type === 'number') return direction === 'desc' ? t('de más a menos {what}', { what: noun }) : t('de menos a más {what}', { what: noun })
  if (type === 'text') {
    return direction === 'asc' ? t('por {what}, de la A a la Z', { what: noun }) : t('por {what}, de la Z a la A', { what: noun })
  }
  return direction === 'desc' ? t('por {what}, de más reciente a más antigua', { what: noun })
    : t('por {what}, de más antigua a más reciente', { what: noun })
}

/**
 * Ordena en pantalla una lista que ha llegado entera y sin páginas. Lo que no tiene dato va
 * siempre al final, y los empates quedan como los dio la API.
 */
export function sortRows<Row, Id extends string>(
  rows: readonly Row[], { order, direction, option }: Sort<Id>,
  values: Record<Id, (row: Row) => string | number | null>,
): Row[] {
  const value = values[order]
  const sign = direction === 'asc' ? 1 : -1
  return [...rows].sort((a, b) => {
    const left = value(a), right = value(b)
    if (left === null || right === null) return Number(left === null) - Number(right === null)
    return sign * (option.type === 'number' ? Number(left) - Number(right)
                                            : compareText(String(left), String(right)))
  })
}
