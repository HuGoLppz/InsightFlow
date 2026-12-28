/**
 * El estado de una carga y lo que se puede hacer con ella (D20, D23, T29).
 *
 * Mientras está en cola o en proceso, se consulta su estado cada `pollMs`.
 * Una carga pendiente de revisar no cuenta en ningún análisis hasta confirmarla;
 * una confirmada se puede revertir, tras confirmarlo en una ventana.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Batch, Company, Overlaps } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatBytes, formatDate, formatInteger } from '../../format'
import { BATCH_STATUS_LABELS } from '../../labels'
import { canImport, canRevert } from '../../permissions'
import { BatchSummary } from './BatchSummary'
import { DISCARDABLE, FINISHED, IN_PROGRESS, STATUS_BADGE } from './batchStatus'
import { IssueList } from './IssueList'
import { t, tn } from '../../i18n'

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
    // Todas las consultas de la empresa llevan su id en segundo lugar. La carga ya está al día.
    void queryClient.invalidateQueries({
      predicate: ({ queryKey }) => queryKey[1] === company.id && queryKey[0] !== 'batch',
    })
  }
  const confirm = useMutation({ mutationFn: () => api.confirmBatch(company.id, batch.id), onSuccess: onDecided })
  const discard = useMutation({ mutationFn: () => api.discardBatch(company.id, batch.id), onSuccess: onDecided })
  const revert = useMutation({
    mutationFn: () => api.revertBatch(company.id, batch.id),
    onSuccess: (updated) => { onDecided(updated); setConfirmingRevert(false) },
  })
  const deciding = confirm.isPending || discard.isPending

  const { status } = batch
  // Se comprueba al abrir la revisión: otra carga se puede confirmar o revertir entre medias (D69).
  const overlaps = useQuery({
    queryKey: ['overlaps', company.id, batch.id],
    queryFn: () => api.getOverlaps(company.id, batch.id),
    enabled: status === 'pending_review',
  })
  const summary = batch.summary
  const actions = (allowed && DISCARDABLE.includes(status)) || (revertAllowed && status === 'confirmed')
  // Tras una carga terminada o fallida se ofrece importar otro archivo con el mismo perfil.
  const canImportAnother = FINISHED.includes(status) || status === 'failed'

  return (
    <div className="stack">
      <div className="card stack">
        <div className="row step-head">
          <div>
            <h2>{t('Estado de la carga')}</h2>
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
              {t('Esperando a que el trabajador la procese. Si no avanza, comprueba que está en marcha (desde backend/: «python -m app.worker»).')}
            </p>
          )}
          {status === 'processing' && (
            <p>
              {t('El trabajador está leyendo el archivo. Con archivos grandes puede tardar unos minutos; puedes salir de esta página, la carga sigue en segundo plano.')}
            </p>
          )}
          {status === 'pending_review' && (
            <p>{t('Revisa el resumen y las incidencias. Mientras no la confirmes, no cuenta en los análisis.')}</p>
          )}
          {status === 'failed' && <p>{t('La carga falló: {reason}', { reason: batch.failure_reason ?? '' })}</p>}
          {status === 'confirmed' && <p>{t('Carga confirmada: sus líneas ya cuentan en los análisis.')}</p>}
          {status === 'discarded' && (
            <p>{t('Carga descartada: no cuenta en los análisis, y sus líneas y su archivo se borrarán.')}</p>
          )}
          {status === 'reverted' && <p>{t('Carga revertida: sus líneas ya no cuentan en los análisis.')}</p>}
        </div>

        {status === 'pending_review' && overlaps.isPending && (
          <p className="muted small">{t('Comprobando si alguna línea ya está en otra carga…')}</p>
        )}
        {status === 'pending_review' && overlaps.isError && (
          <div className="stack">
            <p>{t('No se ha podido comprobar si alguna línea ya está en otra carga.')}</p>
            <ErrorMessage error={overlaps.error} />
          </div>
        )}
        {status === 'pending_review' && overlaps.data && overlaps.data.lines > 0 && (
          <OverlapWarning company={company} overlaps={overlaps.data} imported={summary?.rows_imported ?? null} />
        )}

        {(actions || (allowed && canImportAnother)) && (
          <div className="row">
            {allowed && status === 'pending_review' && (
              <button type="button" className="btn btn-primary" disabled={deciding || overlaps.isPending}
                      onClick={() => confirm.mutate()}>
                {t('Confirmar la carga')}
              </button>
            )}
            {allowed && DISCARDABLE.includes(status) && (
              <button type="button" className="btn btn-danger" disabled={deciding}
                      onClick={() => discard.mutate()}>
                {t('Descartar la carga')}
              </button>
            )}
            {revertAllowed && status === 'confirmed' && (
              <button type="button" className="btn btn-danger" onClick={() => setConfirmingRevert(true)}>
                {t('Revertir la carga')}
              </button>
            )}
            {allowed && canImportAnother && (
              <Link to={`/empresas/${company.id}/datos/importar`} state={{ profileId: batch.profile_id }}
                    className="btn btn-secondary">
                {t('Importar otro archivo')}
              </Link>
            )}
          </div>
        )}
        <ErrorMessage error={confirm.error ?? discard.error} />
      </div>

      {confirmingRevert && (
        <ConfirmDialog
          title={t('¿Revertir la carga?')}
          confirmLabel={t('Revertir la carga')}
          busy={revert.isPending}
          error={revert.error}
          onConfirm={() => revert.mutate()}
          onCancel={() => { setConfirmingRevert(false); revert.reset() }}
        >
          <p>
            {summary
              ? tn('Las {n} líneas de «{file}» dejarán de contar en tus cifras al momento. Después se borrarán, junto con el archivo.',
                   'Las {n} líneas de «{file}» dejarán de contar en tus cifras al momento. Después se borrarán, junto con el archivo.',
                   { n: summary.rows_imported, file: batch.source_filename })
              : t('Las líneas de «{file}» dejarán de contar en tus cifras al momento. Después se borrarán, junto con el archivo.',
                  { file: batch.source_filename })}
          </p>
          <p>{t('Esto no se puede deshacer: para recuperarlas habría que importar el archivo otra vez.')}</p>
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

/** D69: se avisa y decide el usuario; no se borra ni se omite ninguna línea. */
function OverlapWarning({ company, overlaps, imported }: {
  company: Company, overlaps: Overlaps, imported: number | null,
}) {
  return (
    <section className="alert stack" aria-label={t('Líneas que ya están en otra carga')}>
      <p>
        <strong>
          {imported !== null
            ? tn('{n} de {total} línea ya está en otra carga confirmada.', '{n} de {total} líneas ya están en otra carga confirmada.',
                 { n: overlaps.lines, total: formatInteger(imported) })
            : tn('{n} línea ya está en otra carga confirmada.', '{n} líneas ya están en otra carga confirmada.', { n: overlaps.lines })}
        </strong>
        {' '}{t('Coinciden la fecha, el pedido, el producto, el cliente, la cantidad y el importe. Si confirmas esta carga, contarán dos veces.')}
      </p>
      <ul>
        {overlaps.batches.map((b) => (
          <li key={b.batch_id}>
            <Link to={`/empresas/${company.id}/datos/cargas/${b.batch_id}`}>{b.source_filename}</Link>
            {b.first_day === b.last_day
              ? tn(': {n} línea, del {day}', ': {n} líneas, del {day}', { n: b.lines, day: formatDate(b.first_day) })
              : tn(': {n} línea, entre el {first} y el {last}', ': {n} líneas, entre el {first} y el {last}',
                   { n: b.lines, first: formatDate(b.first_day), last: formatDate(b.last_day) })}
          </li>
        ))}
      </ul>
      <p>
        {t('Si son las mismas ventas, descarta esta carga e importa un archivo sin esos días, o revierte la anterior. Si son ventas distintas que coinciden en todo, puedes confirmarla.')}
      </p>
    </section>
  )
}
