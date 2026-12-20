/**
 * El estado de una carga y lo que se puede hacer con ella (D20, D23, T29).
 *
 * Mientras está en cola o en proceso, se consulta su estado cada `pollMs`.
 * Una carga pendiente de revisar no cuenta en ningún análisis hasta confirmarla;
 * una confirmada se puede revertir, tras confirmarlo en una ventana.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Batch, Company, ImportSummary } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatBytes, formatInteger } from '../../format'
import { BATCH_STATUS_LABELS } from '../../labels'
import { canImport, canRevert } from '../../permissions'
import { BatchSummary } from './BatchSummary'
import { DISCARDABLE, FINISHED, IN_PROGRESS, STATUS_BADGE } from './batchStatus'
import { IssueList } from './IssueList'

type Props = {
  company: Company
  batch: Batch
}

export function BatchReview({ company, batch }: Props) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [confirmingRevert, setConfirmingRevert] = useState(false)
  // Confirmar, descartar e importar otro archivo; revertir es aparte (D48).
  const allowed = canImport(company)
  const revertAllowed = canRevert(company)

  // La respuesta trae la carga con su nuevo estado: se usa tal cual. Las cifras
  // del panel y el historial cambian, así que se vuelven a pedir.
  const onDecided = (updated: Batch) => {
    queryClient.setQueryData(['batch', company.id, batch.id], updated)
    for (const key of ['coverage', 'indicators', 'evolution', 'batches', 'all-batches']) {
      void queryClient.invalidateQueries({ queryKey: [key, company.id] })
    }
  }
  const confirm = useMutation({ mutationFn: () => api.confirmBatch(company.id, batch.id), onSuccess: onDecided })
  const discard = useMutation({ mutationFn: () => api.discardBatch(company.id, batch.id), onSuccess: onDecided })
  const revert = useMutation({
    mutationFn: () => api.revertBatch(company.id, batch.id),
    onSuccess: (updated) => { onDecided(updated); setConfirmingRevert(false) },
  })
  const deciding = confirm.isPending || discard.isPending

  const { status } = batch
  // La API publica el resumen sin forma fija; su forma está en ImportSummary.
  const summary = batch.summary as ImportSummary | null
  const actions = (allowed && DISCARDABLE.includes(status)) || (revertAllowed && status === 'confirmed')
  // Tras una carga terminada o fallida se ofrece importar otro archivo con el mismo perfil.
  const canImportAnother = FINISHED.includes(status) || status === 'failed'

  return (
    <div className="stack">
      <div className="card stack">
        <div className="row step-head">
          <div>
            <h2>Estado de la carga</h2>
            <p className="muted small">
              {batch.source_filename} · {formatBytes(batch.source_size_bytes)}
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
          {status === 'processing' && (
            <p>
              El trabajador está leyendo el archivo. Con archivos grandes puede tardar unos minutos;
              puedes salir de esta página, la carga sigue en segundo plano.
            </p>
          )}
          {status === 'pending_review' && (
            <p>Revisa el resumen y las incidencias. Mientras no la confirmes, no cuenta en los análisis.</p>
          )}
          {status === 'failed' && <p>La carga falló: {batch.failure_reason}</p>}
          {status === 'confirmed' && <p>Carga confirmada: sus líneas ya cuentan en los análisis.</p>}
          {status === 'discarded' && (
            <p>Carga descartada: no cuenta en los análisis, y sus líneas y su archivo se borrarán.</p>
          )}
          {status === 'reverted' && <p>Carga revertida: sus líneas ya no cuentan en los análisis.</p>}
        </div>

        {(actions || (allowed && canImportAnother)) && (
          <div className="row">
            {allowed && status === 'pending_review' && (
              <button type="button" className="btn btn-primary" disabled={deciding}
                      onClick={() => confirm.mutate()}>
                Confirmar la carga
              </button>
            )}
            {allowed && DISCARDABLE.includes(status) && (
              <button type="button" className="btn btn-danger" disabled={deciding}
                      onClick={() => discard.mutate()}>
                Descartar la carga
              </button>
            )}
            {revertAllowed && status === 'confirmed' && (
              <button type="button" className="btn btn-danger" onClick={() => setConfirmingRevert(true)}>
                Revertir la carga
              </button>
            )}
            {allowed && canImportAnother && (
              <Link to={`/empresas/${company.id}/importar`} state={{ profileId: batch.profile_id }}
                    className="btn btn-secondary">
                Importar otro archivo
              </Link>
            )}
          </div>
        )}
        <ErrorMessage error={confirm.error ?? discard.error} />
      </div>

      {confirmingRevert && (
        <ConfirmDialog
          title="¿Revertir la carga?"
          confirmLabel="Revertir la carga"
          busy={revert.isPending}
          error={revert.error}
          onConfirm={() => revert.mutate()}
          onCancel={() => { setConfirmingRevert(false); revert.reset() }}
        >
          <p>
            Las {summary ? `${formatInteger(summary.rows_imported)} líneas` : 'líneas'} de
            «{batch.source_filename}» dejarán de contar en el panel al momento. Después se
            borrarán, junto con el archivo.
          </p>
          <p>Esto no se puede deshacer: para recuperarlas habría que importar el archivo otra vez.</p>
        </ConfirmDialog>
      )}

      {summary && (
        <>
          <BatchSummary summary={summary} timeZone={company.timezone} />
          <IssueList companyId={company.id} batchId={batch.id} />
        </>
      )}
    </div>
  )
}
