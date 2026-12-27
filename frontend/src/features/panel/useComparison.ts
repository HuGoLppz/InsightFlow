/**
 * Con qué se compara el periodo del panel (D74) y, si son otras fechas, cuáles (D86).
 * Va en la dirección, para poder enlazarlo.
 */

import { useSearchParams } from 'react-router'
import type { Comparison } from '../../api/types'
import type { Period } from './period'

const PARAM: Record<Comparison, string | null> = { previous: null, year: 'anual', custom: 'fechas' }
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/

export function useComparison() {
  const [params, setParams] = useSearchParams()
  const from = params.get('comparar_desde') ?? ''
  const to = params.get('comparar_hasta') ?? ''
  const valid = ISO_DAY.test(from) && ISO_DAY.test(to) && from <= to
  // Unas fechas que faltan o no valen (un enlace a medias) se comparan como de costumbre.
  const comparison: Comparison = params.get('comparar') === 'anual' ? 'year'
    : params.get('comparar') === 'fechas' && valid ? 'custom' : 'previous'
  const other: Period | undefined = comparison === 'custom' ? { from, to } : undefined

  /** `dates` solo se usa con 'custom'. */
  function choose(next: Comparison, dates?: Period) {
    setParams((old) => {
      const result = new URLSearchParams(old)
      for (const key of ['comparar', 'comparar_desde', 'comparar_hasta']) result.delete(key)
      const value = PARAM[next]
      if (value) result.set('comparar', value)
      if (next === 'custom' && dates) {
        result.set('comparar_desde', dates.from)
        result.set('comparar_hasta', dates.to)
      }
      return result
    })
  }
  return { comparison, other, choose }
}
