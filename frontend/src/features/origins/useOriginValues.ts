/** Las dimensiones con datos en la empresa y sus valores (D80). */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'

export function useOriginValues(company: Company) {
  const api = useApi()
  return useQuery({
    queryKey: ['origin-values', company.id],
    queryFn: () => api.getOriginValues(company.id),
  })
}
