import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'

/** Los avisos de la empresa (D111). El trabajador los calcula aparte: se vuelven a pedir cada minuto. */
export function useAlerts(company: Company) {
  const api = useApi()
  return useQuery({
    queryKey: ['alerts', company.id],
    queryFn: () => api.listAlerts(company.id),
    refetchInterval: 60_000,
  })
}
