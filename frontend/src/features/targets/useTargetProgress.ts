import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'

/** Cómo va el objetivo del mes de la última venta (D89). */
export function useTargetProgress(company: Company) {
  const api = useApi()
  return useQuery({
    queryKey: ['target-progress', company.id],
    queryFn: () => api.getTargetProgress(company.id),
  })
}
