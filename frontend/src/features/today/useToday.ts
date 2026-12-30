/**
 * El periodo, los filtros y las cifras de «Hoy». Lo piden la cabecera y el resto de la pantalla:
 * con las mismas claves, cada petición sale una sola vez.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, IndicatorSummary } from '../../api/types'
import { useComparison } from '../filters/useComparison'
import { usePlace, type Scope } from '../geography/usePlace'
import { bucketEnd, type Period } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { useTargetProgress } from '../targets/useTargetProgress'

export type Coverage = { first: string, last: string }

export function useCoverage(company: Company) {
  const api = useApi()
  return useQuery({ queryKey: ['coverage', company.id], queryFn: () => api.getCoverage(company.id) })
}

/** Un mes desde el día 1: entero, o hasta el último día con ventas. */
export function isMonth({ from, to }: Period, lastDay: string): boolean {
  return from.endsWith('-01') && from.slice(0, 7) === to.slice(0, 7)
    && (to === lastDay || to === bucketEnd(from, 'month'))
}

/** El objetivo del mes que se mira o, con otro periodo, el del último día con ventas (`own`: false). */
export function useGoal(company: Company, coverage: Coverage) {
  const { period } = usePeriod(coverage)
  const own = isMonth(period, coverage.last)
  const month = own && period.from.slice(0, 7) !== coverage.last.slice(0, 7) ? period.from : undefined
  return { goal: useTargetProgress(company, month), own }
}

export function useToday(company: Company, coverage: Coverage) {
  const api = useApi()
  const periodState = usePeriod(coverage)
  const [place, setPlace] = usePlace()
  const compared = useComparison(periodState)
  const { goal } = useGoal(company, coverage)
  const { comparison, other } = compared
  const comparing = comparison !== 'none'
  // Sin decir nada, la API compara con el periodo anterior.
  const compare = comparison === 'previous' || comparison === 'none' ? undefined : comparison
  const scope: Scope = { ...periodState.period, ...place }

  const summary = useQuery({
    queryKey: ['indicators', company.id, scope, compare, other],
    queryFn: () => api.getIndicators(company.id, scope, compare, other),
    // Al cambiar de periodo, las cifras anteriores siguen a la vista hasta que llegan las nuevas.
    placeholderData: keepPreviousData,
  })
  // D108: solo hay algo que explicar cuando hay con qué comparar.
  const explain = comparing && Boolean(summary.data?.previous)
  const why = useQuery({
    queryKey: ['why', company.id, scope, compare, other],
    queryFn: () => api.getWhyChanged(company.id, scope, compare, other),
    enabled: explain,
    placeholderData: keepPreviousData,
  })
  // Lo de la cabecera llega de una vez, para que la página no salte; lo que falla no hace esperar.
  const waiting = [goal, ...(explain ? [why] : [])].some((q) => q.isPending && q.failureCount === 0)
  return {
    periodState, compared, place, setPlace, scope, summary, why, explain,
    ready: !summary.isPending && !waiting,
    data: summary.data && (comparing ? summary.data : withoutComparison(summary.data)),
  }
}

/** La API compara siempre: si se ha elegido no comparar, no se enseña. */
function withoutComparison(data: IndicatorSummary): IndicatorSummary {
  return {
    ...data, previous: null, changes: null, comparison_unavailable_reason: null, length_warning: null,
    margins: data.margins?.map((margin) => ({ ...margin, previous: null })),
  }
}
