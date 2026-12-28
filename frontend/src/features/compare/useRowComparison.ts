/**
 * Comparar cada fila de una lista o de un informe con otro periodo (D120). Va en la dirección,
 * como en el panel; aquí, sin elegir nada no se compara.
 */

import { useSearchParams } from 'react-router'
import type { CompareQuery } from '../../api/client'
import type { Comparison } from '../../api/types'
import type { Period } from '../panel/period'

export type RowComparison = Comparison | 'none'

const VALUES: Record<Comparison, string> = { previous: 'anterior', year: 'anual', custom: 'fechas' }
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/

/** Las claves de la dirección. */
export const COMPARE_PARAMS = ['comparar', 'comparar_desde', 'comparar_hasta']

export function useRowComparison() {
  const [params, setParams] = useSearchParams()
  const from = params.get('comparar_desde') ?? ''
  const to = params.get('comparar_hasta') ?? ''
  const valid = ISO_DAY.test(from) && ISO_DAY.test(to) && from <= to
  const asked = (Object.keys(VALUES) as Comparison[]).find((id) => VALUES[id] === params.get('comparar'))
  const comparison: RowComparison = !asked || (asked === 'custom' && !valid) ? 'none' : asked
  const other: Period | undefined = comparison === 'custom' ? { from, to } : undefined
  // Lo que se añade a cada petición: nada, si no se compara.
  const query: CompareQuery = comparison === 'none' ? {}
    : { compare: comparison, compare_from: other?.from, compare_to: other?.to }

  /** `dates` solo se usa con 'custom'. */
  function choose(next: RowComparison, dates?: Period) {
    setParams((old) => {
      const result = new URLSearchParams(old)
      for (const key of COMPARE_PARAMS) result.delete(key)
      if (next !== 'none') result.set('comparar', VALUES[next])
      if (next === 'custom' && dates) {
        result.set('comparar_desde', dates.from)
        result.set('comparar_hasta', dates.to)
      }
      return result
    })
  }
  return { comparison, other, query, on: comparison !== 'none', choose }
}
