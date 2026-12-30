/** Todas las cargas de la empresa: para saber de dónde salen las cifras y qué queda por confirmar. */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Batch, Company } from '../../api/types'

const PAGE_SIZE = 200

export function useBatches(company: Company) {
  const api = useApi()
  return useQuery({
    queryKey: ['all-batches', company.id],
    queryFn: async () => {
      // El historial va por páginas; aquí hacen falta todas las cargas.
      const all: Batch[] = []
      let cursor: string | undefined
      do {
        const page = await api.listBatches(company.id, { cursor, limit: PAGE_SIZE })
        all.push(...page.items)
        cursor = page.next_cursor ?? undefined
      } while (cursor)
      return all
    },
  })
}
