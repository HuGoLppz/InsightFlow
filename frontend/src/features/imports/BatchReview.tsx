/**
 * Pasos 3 y 4: seguir la carga hasta que se procesa, revisarla y decidir (D20, D23).
 *
 * Mientras está en cola o en proceso, se consulta su estado cada `pollMs`.
 * Una carga pendiente de revisar no cuenta en ningún análisis hasta confirmarla.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Batch, BatchStatus, Company, ImportSummary } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatBytes } from '../../format'
import { BATCH_STATUS_LABELS } from '../../labels'
import { BatchSummary } from './BatchSummary'
import { IssueList } from './IssueList'

const IN_PROGRESS: BatchStatus[] = ['queued', 'processing']
// D23: se pueden descartar las cargas en cola, pendientes de revisar o fallidas.
const DISCARDABLE: BatchStatus[] = ['queued', 'pending_review', 'failed']
const FINISHED: BatchStatus[] = ['confirmed', 'discarded', 'reverted']

// El color acompaña al nombre del estado, nunca lo sustituye.
const STATUS_BADGE: Record<BatchStatus, string> = {
  queued: 'badge-info',
  processing: 'badge-info',
  pending_review: 'badge-warn',
  confirmed: 'badge-good',
  discarded: '',
  failed: 'badge-bad',
  reverted: '',
}

type Props = {
  company: Company
  batchId: string
  pollMs: number
  onImportAnother: () => void
}

export function BatchReview({ company, batchId, pollMs, onImportAnother }: Props) {
  const api = useApi()
  const queryClient = useQueryClient()
  const queryKey = ['batch', company.id, batchId]

  const batch = useQuery({
    queryKey,
    queryFn: () => api.getBatch(company.id, batchId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status && IN_PROGRESS.includes(status) ? pollMs : false
    },
  })

  // La respuesta trae la carga con su nuevo estado: se usa tal cual.
  const onDecided = (updated: Batch) => queryClient.setQueryData(queryKey, updated)
  const confirm = useMutation({ mutationFn: () => api.confirmBatch(company.id, batchId), onSuccess: onDecided })
  const discard = useMutation({ mutationFn: () => api.discardBatch(company.id, batchId), onSuccess: onDecided })
  const deciding = confirm.isPending || discard.isPending

  if (batch.isPending) return <p className="muted">Cargando la carga…</p>
  if (batch.isError) return <ErrorMessage error={batch.error} />

  const { status } = batch.data
  // La API publica el resumen sin forma fija; su forma está en ImportSummary.
  const summary = batch.data.summary as ImportSummary | null

  return (
    <div className="stack">
      <div className="card stack">
        <div className="row step-head">
          <div>
            <h2>Revisión de la carga</h2>
            <p className="muted small">
              {batch.data.source_filename} · {formatBytes(batch.data.source_size_bytes)}
            </p>
          </div>
          <span className={`badge ${STATUS_BADGE[status]}`}>
            {IN_PROGRESS.includes(status) && <span className="spinner" aria-hidden="true" />}
            {BATCH_STATUS_LABELS[status]}
          </span>
        </div>

        <div className={status === 'failed' ? 'alert' : 'notice'}>
          {status === 'queued' && (
            <p>
              Esperando a que el trabajador la procese. Si no avanza, comprueba que está en marcha
              (desde backend/: «python -m app.worker»).
            </p>
          )}
          {status === 'processing' && <p>El trabajador está leyendo el archivo…</p>}
          {status === 'pending_review' && (
            <p>Revisa el resumen y las incidencias. Mientras no la confirmes, no cuenta en los análisis.</p>
          )}
          {status === 'failed' && <p>La carga falló: {batch.data.failure_reason}</p>}
          {status === 'confirmed' && <p>Carga confirmada: sus líneas ya cuentan en los análisis.</p>}
          {status === 'discarded' && (
            <p>Carga descartada: no cuenta en los análisis, y sus líneas y su archivo se borrarán.</p>
          )}
          {status === 'reverted' && <p>Carga revertida: sus líneas ya no cuentan en los análisis.</p>}
        </div>

        {(DISCARDABLE.includes(status) || FINISHED.includes(status)) && (
          <div className="row">
            {status === 'pending_review' && (
              <button type="button" className="btn btn-primary" disabled={deciding}
                      onClick={() => confirm.mutate()}>
                Confirmar la carga
              </button>
            )}
            {DISCARDABLE.includes(status) && (
              <button type="button" className="btn btn-danger" disabled={deciding}
                      onClick={() => discard.mutate()}>
                Descartar la carga
              </button>
            )}
            {FINISHED.includes(status) && (
              <button type="button" className="btn btn-secondary" onClick={onImportAnother}>
                Importar otro archivo
              </button>
            )}
          </div>
        )}
        <ErrorMessage error={confirm.error ?? discard.error} />
      </div>

      {summary && (
        <>
          <BatchSummary summary={summary} timeZone={company.timezone} />
          <IssueList companyId={company.id} batchId={batchId} />
        </>
      )}
    </div>
  )
}
