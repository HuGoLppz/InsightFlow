/**
 * Con qué se compara el periodo (D74, D86 y D120). Va en la dirección; si no dice nada, es la
 * comparación de siempre (D125 y D130).
 */

import { useSearchParams } from 'react-router'
import type { CompareQuery } from '../../api/client'
import type { Comparison } from '../../api/types'
import { previousPeriod, sameDaysMonthBefore, yearBefore, type Period } from '../panel/period'
import type { PeriodState } from '../panel/usePeriod'
import { COMPARE_PARAMS } from './keys'

export type Compared = Comparison | 'none'

const VALUES: Record<Compared, string> = { previous: 'anterior', year: 'anual', custom: 'fechas', none: 'nada' }
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/

type Choice = { comparison: Compared, other?: Period }

export type ComparisonState = Choice & {
  /** Es la de siempre: nadie ha elegido otra. */
  usual: boolean
  period: Period
  /** Lo que se añade a cada petición: nada, si no se compara. */
  query: CompareQuery
  /** `dates` solo se usa con 'custom'; sin ellas, las que ya se comparaban. */
  choose: (next: Compared, dates?: Period) => void
}

/**
 * Los mismos días del año anterior. Si entonces aún no había ventas, los mismos días del mes
 * anterior, cuando el periodo es un mes desde el día 1; si no, el periodo anterior.
 */
export function usualComparison(period: Period, firstDay: string): Choice {
  if (firstDay <= yearBefore(period).from) return { comparison: 'year' }
  if (period.from.endsWith('-01') && period.from.slice(0, 7) === period.to.slice(0, 7)) {
    return { comparison: 'custom', other: sameDaysMonthBefore(period) }
  }
  return { comparison: 'previous' }
}

/** `whenNothing`: qué se compara sin elegir nada. En los informes a medida, nada (D120). */
export function useComparison({ period, coverage }: PeriodState, whenNothing: 'usual' | 'none' = 'usual'): ComparisonState {
  const [params, setParams] = useSearchParams()
  const from = params.get('comparar_desde') ?? ''
  const to = params.get('comparar_hasta') ?? ''
  const valid = ISO_DAY.test(from) && ISO_DAY.test(to) && from <= to
  const asked = (Object.keys(VALUES) as Compared[]).find((id) => VALUES[id] === params.get('comparar'))
  // Unas fechas que faltan o no valen (un enlace a medias) son como no decir nada.
  const chosen = asked === undefined || (asked === 'custom' && !valid) ? null : asked
  const choice: Choice = chosen === 'custom' ? { comparison: chosen, other: { from, to } }
    : chosen ? { comparison: chosen }
      : whenNothing === 'none' ? { comparison: 'none' } : usualComparison(period, coverage.first)
  const { comparison, other } = choice

  function choose(next: Compared, dates?: Period) {
    const days = dates ?? other ?? (comparison === 'previous' ? previousPeriod(period) : yearBefore(period))
    setParams((old) => {
      const result = new URLSearchParams(old)
      for (const key of COMPARE_PARAMS) result.delete(key)
      if (next === 'none' && whenNothing === 'none') return result
      result.set('comparar', VALUES[next])
      if (next === 'custom') {
        result.set('comparar_desde', days.from)
        result.set('comparar_hasta', days.to)
      }
      return result
    })
  }

  return {
    ...choice, usual: chosen === null, period, choose,
    query: comparison === 'none' ? {} : { compare: comparison, compare_from: other?.from, compare_to: other?.to },
  }
}
