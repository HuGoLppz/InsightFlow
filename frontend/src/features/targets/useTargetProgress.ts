import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'

/** Cómo va el objetivo de un mes (cualquier día suyo); sin él, del mes de la última venta (D89). */
export function useTargetProgress(company: Company, month?: string) {
  const api = useApi()
  return useQuery({
    queryKey: ['target-progress', company.id, month],
    queryFn: () => api.getTargetProgress(company.id, month),
    placeholderData: keepPreviousData,
  })
}
