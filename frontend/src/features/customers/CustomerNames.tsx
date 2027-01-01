/**
 * El nombre de un cliente junto a su código (D142). Se pide aparte, por los códigos que se ven: los
 * análisis siguen trabajando solo con códigos. Si no hay nombre, o si falla, queda el código.
 */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'

const MAX_CODES = 500        // Los que admite la API de una vez.

export function useCustomerNames(company: Company, codes: string[]): Record<string, string> {
  const api = useApi()
  const asked = [...new Set(codes)].sort().slice(-MAX_CODES)
  const names = useQuery({
    queryKey: ['customer-names', company.id, asked],
    queryFn: () => api.getCustomerNames(company.id, asked),
    enabled: asked.length > 0,
    staleTime: 5 * 60_000,
    retry: false,
    placeholderData: (previous) => previous,
  })
  return names.data?.names ?? {}
}

/** El nombre, en pequeño bajo el código. Nada si no lo hay o si ya es el código. */
export function CustomerName({ names, code }: { names: Record<string, string>, code: string }) {
  const name = names[code]
  if (!name || name.toLowerCase() === code.toLowerCase()) return null
  return <small className="customer-name">{name}</small>
}
