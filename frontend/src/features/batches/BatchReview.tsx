/**
 * El estado de una carga y lo que se puede hacer con ella (D20, D23, T29).
 *
 * Mientras está en cola o en proceso, se consulta su estado cada `pollMs`.
 * Una carga pendiente de revisar no cuenta en ningún análisis hasta confirmarla;
 * una confirmada se puede revertir, tras confirmarlo en una ventana.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Batch, Company, Overlaps } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatBytes, formatDate, formatInteger } from '../../format'
import { BATCH_STATUS_LABELS } from '../../labels'
import { canImport, canRevert } from '../../permissions'
import { ImportFigures } from '../imports/ImportFigures'
import { BatchSummary } from './BatchSummary'
import { REVIEW_REASONS } from './reviewReasons'
import { DISCARDABLE, FINISHED, IN_PROGRESS, STATUS_BADGE } from './batchStatus'
import { localDay } from './dates'
import { IssueList } from './IssueList'
import { t, tn, tx } from '../../i18n'

type Props = {
  company: Company
  batch: Batch
  /** Cuándo se consultó su estado (milisegundos): para saber si lleva mucho esperando. */
  checkedAt: number
}

/** Una carga en cola suele empezar en segundos: pasado esto, algo va mal. */
const LONG_WAIT_MINUTES = 3

export function BatchReview({ company, batch, checkedAt }: Props) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [confirmingRevert, setConfirmingRevert] = useState(false)
  const [confirmingDiscard, setConfirmingDiscard] = useState(false)
  const [confirmingRepeated, setConfirmingRepeated] = useState(false)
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
  const confirm = useMutation({
    mutationFn: (onlyNew: boolean) => api.confirmBatch(company.id, batch.id, onlyNew), onSuccess: onDecided,
  })
  const discard = useMutation({
    mutationFn: () => api.discardBatch(company.id, batch.id),
    onSuccess: (updated) => { onDecided(updated); setConfirmingDiscard(false) },
  })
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
  const repeated = overlaps.data?.lines ?? 0
  const removable = overlaps.data?.removable ?? 0
  // Lo que quedaría al quitar las que ya están en otra carga (D137).
  const fresh = Math.max(0, (batch.summary?.rows_imported ?? 0) - removable)
  const summary = batch.summary
  // El botón que se ha pulsado ya no está: el foco pasa a lo que ha ocurrido, y se lee.
  const outcome = useRef<HTMLDivElement>(null)
  const decided = confirm.isSuccess || discard.isSuccess || revert.isSuccess
  useEffect(() => { if (decided) outcome.current?.focus() }, [decided, status])
  const waited = Math.floor((checkedAt - Date.parse(batch.created_at)) / 60_000)
  const actions = (allowed && DISCARDABLE.includes(status)) || (revertAllowed && status === 'confirmed')
  // Tras una carga terminada o fallida se ofrece importar otro archivo con el mismo perfil.
  const canImportAnother = FINISHED.includes(status) || status === 'failed'

  return (
    <div className="stack">
      <section className="stack" aria-label={t('Estado de la carga')}>
        <p className="batch-state">
          <span className={`badge ${STATUS_BADGE[status]}`}>
            {IN_PROGRESS.includes(status) && <span className="spinner" aria-hidden="true" />}
            {BATCH_STATUS_LABELS[status]}
          </span>
          <span className="muted">{formatBytes(batch.source_size_bytes)}</span>
        </p>

        {summary && (
          <ImportFigures netSales={batch.net_sales} sales={summary.line_type_counts.sale ?? 0}
                         first={summary.first_transaction} last={summary.last_transaction} timeZone={company.timezone} />
        )}

        <div ref={outcome} tabIndex={-1} role="status" className={status === 'failed' ? 'alert' : 'batch-outcome'}>
          {status === 'queued' && waited < LONG_WAIT_MINUTES && (
            <p>{t('En cola: suele empezar en unos segundos. Puedes salir de esta página, la carga sigue sola.')}</p>
          )}
          {status === 'queued' && waited >= LONG_WAIT_MINUTES && (
            <p className="notice">
              {tx('Lleva {n} minutos esperando, más de lo normal. No hace falta subirlo otra vez: <a>avísanos desde «Ayuda»</a> con el nombre del archivo.',
                  { n: formatInteger(waited), a: (text) => <Link to={`/empresas/${company.id}/ayuda`}>{text}</Link> })}
            </p>
          )}
          {status === 'processing' && (
            <p>
              {t('Leyendo el archivo. Suele tardar unos segundos y, si es muy grande, unos minutos. Puedes salir de esta página, la carga sigue sola.')}
            </p>
          )}
          {status === 'pending_review' && (
            <p>
              {summary && summary.rows_with_errors > 0
                && <>{tn('{n} fila tiene errores y se queda fuera: está en las incidencias.',
                         '{n} filas tienen errores y se quedan fuera: están en las incidencias.', { n: summary.rows_with_errors })}{' '}</>}
              {t('Mientras no la confirmes, no cuenta en los análisis.')}
              {batch.review_reason && <>{' '}{t('No se ha confirmado sola: {reason}', { reason: REVIEW_REASONS[batch.review_reason] })}</>}
            </p>
          )}
          {status === 'failed' && <p>{t('La carga falló: {reason}', { reason: batch.failure_reason ?? '' })}</p>}
          {status === 'confirmed' && (
            <p>
              {batch.auto_confirmed
                ? t('Se ha confirmado sola, porque no había nada que mirar: sus líneas ya cuentan en los análisis.')
                : t('Carga confirmada: sus líneas ya cuentan en los análisis.')}
              {(summary?.lines_already_imported ?? 0) > 0
                && <>{' '}{tn('Se quitó {n} línea que ya estaba en otra carga.', 'Se quitaron {n} líneas que ya estaban en otra carga.',
                              { n: summary!.lines_already_imported })}</>}
            </p>
          )}
          {status === 'discarded' && (
            <p>{t('Carga descartada: no cuenta en los análisis, y sus líneas y su archivo se borrarán.')}</p>
          )}
          {status === 'reverted' && <p>{t('Carga revertida: sus líneas ya no cuentan en los análisis.')}</p>}
        </div>

        {status === 'confirmed' && summary?.first_transaction && summary.last_transaction && (
          <Changed company={company} first={summary.first_transaction} last={summary.last_transaction} />
        )}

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
            {allowed && status === 'pending_review' && (repeated > 0 ? (
              <>
                {removable > 0 && fresh > 0 && (
                  <button type="button" className="btn btn-primary" disabled={deciding} onClick={() => confirm.mutate(true)}>
                    {tn('Confirmar solo la línea nueva', 'Confirmar solo las {n} líneas nuevas', { n: fresh })}
                  </button>
                )}
                {/* Contaría ventas dos veces: ni es lo que se propone ni basta un clic (D135). */}
                <button type="button" className="btn btn-secondary" disabled={deciding} onClick={() => setConfirmingRepeated(true)}>
                  {t('Confirmarlas todas')}
                </button>
              </>
            ) : (
              <button type="button" className="btn btn-primary" disabled={deciding || overlaps.isPending}
                      onClick={() => confirm.mutate(false)}>
                {t('Confirmar la carga')}
              </button>
            ))}
            {allowed && DISCARDABLE.includes(status) && (
              <button type="button" className="btn btn-danger" disabled={deciding}
                      onClick={() => setConfirmingDiscard(true)}>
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
        {!confirmingRepeated && <ErrorMessage error={confirm.error} />}
      </section>

      {confirmingRepeated && status === 'pending_review' && (
        <ConfirmDialog
          title={t('¿Contar esas ventas dos veces?')}
          confirmLabel={t('Confirmarlas todas')}
          busy={confirm.isPending}
          error={confirm.error}
          onConfirm={() => confirm.mutate(false)}
          onCancel={() => { setConfirmingRepeated(false); confirm.reset() }}
        >
          <p>{tn('{n} línea de este archivo ya está en otra carga confirmada, y se sumará otra vez.',
                 '{n} líneas de este archivo ya están en otra carga confirmada, y se sumarán otra vez.', { n: repeated })}</p>
          <p>{t('Hazlo solo si son ventas distintas que coinciden en todo.')}</p>
        </ConfirmDialog>
      )}

      {confirmingDiscard && (
        <ConfirmDialog
          title={t('¿Descartar la carga?')}
          confirmLabel={t('Descartar la carga')}
          busy={discard.isPending}
          error={discard.error}
          onConfirm={() => discard.mutate()}
          onCancel={() => { setConfirmingDiscard(false); discard.reset() }}
        >
          <p>{t('«{file}» no contará en tus cifras, y se borrará lo que se ha leído de él.', { file: batch.source_filename })}</p>
          <p>{t('Esto no se puede deshacer: para recuperarlo habría que importar el archivo otra vez.')}</p>
        </ConfirmDialog>
      )}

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
          <IssueList companyId={company.id} batchId={batch.id} />
          <BatchSummary summary={summary} timeZone={company.timezone} />
        </>
      )}
    </div>
  )
}

/** Dónde se ve lo que ha cambiado al confirmarla, ya en los días de sus ventas. */
function Changed({ company, first, last }: { company: Company, first: string, last: string }) {
  const days = `desde=${localDay(first, company.timezone)}&hasta=${localDay(last, company.timezone)}`
  const base = `/empresas/${company.id}`
  return (
    <nav className="batch-changed" aria-label={t('Lo que ha cambiado, en esos días')}>
      <h2>{t('Lo que ha cambiado, en esos días')}</h2>
      <ul>
        <li><Link to={`${base}?${days}`}>{t('Cómo van las ventas')}</Link></li>
        <li><Link to={`${base}/productos?${days}`}>{t('Qué productos se venden')}</Link></li>
        <li><Link to={`${base}/clientes?${days}`}>{t('Quién ha comprado')}</Link></li>
      </ul>
    </nav>
  )
}

/** D69: se avisa y decide el usuario: solo las nuevas (D137), todas o ninguna. */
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
        {' '}{t('Coinciden la fecha, el pedido, el producto, el cliente, la cantidad y el importe. Si las confirmas todas, contarán dos veces.')}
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
        {overlaps.removable >= (imported ?? Infinity)
          ? t('No trae ninguna venta nueva: puedes descartarla. Si son ventas distintas que coinciden en todo, confírmalas todas.')
          : t('Lo normal es confirmar solo las nuevas. Si son ventas distintas que coinciden en todo, confírmalas todas.')}
      </p>
    </section>
  )
}
