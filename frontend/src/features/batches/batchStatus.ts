/** Estados de una carga: cuáles están en curso, cuáles se pueden descartar y su color. */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { BatchStatus, Company } from '../../api/types'

export const IN_PROGRESS: BatchStatus[] = ['queued', 'processing']
// D23: se pueden descartar las cargas en cola, pendientes de revisar o fallidas.
export const DISCARDABLE: BatchStatus[] = ['queued', 'pending_review', 'failed']
/** Aún falta algo por hacer: esperar, confirmarla o descartarla. */
export const TO_DECIDE: BatchStatus[] = ['queued', 'processing', 'pending_review', 'failed']
export const FINISHED: BatchStatus[] = ['confirmed', 'discarded', 'reverted']

// El color acompaña al nombre del estado, nunca lo sustituye.
export const STATUS_BADGE: Record<BatchStatus, string> = {
  queued: 'badge-info',
  processing: 'badge-info',
  pending_review: 'badge-warn',
  confirmed: 'badge-good',
  discarded: '',
  failed: 'badge-bad',
  reverted: '',
}

/** Pide la carga y la mantiene al día mientras se procesa. */
export function useBatch(company: Company, batchId: string, pollMs: number) {
  const api = useApi()
  return useQuery({
    queryKey: ['batch', company.id, batchId],
    queryFn: () => api.getBatch(company.id, batchId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status && IN_PROGRESS.includes(status) ? pollMs : false
    },
  })
}
