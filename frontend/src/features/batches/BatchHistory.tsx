/** Tarea 4.3: historial de cargas de la empresa, por páginas (T19, T29). */

import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDate, formatDateTime, formatInteger } from '../../format'
import { BATCH_STATUS_LABELS } from '../../labels'
import { canImport } from '../../permissions'
import { STATUS_BADGE } from './batchStatus'
import { localDay } from './dates'
import './Batches.css'

const PAGE_SIZE = 50

export function BatchHistory({ company }: { company: Company }) {
  const api = useApi()
  const batches = useInfiniteQuery({
    queryKey: ['batches', company.id],
    queryFn: ({ pageParam }) => api.listBatches(company.id, { cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = batches.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <>
      <header className="page-header">
        <h1>Cargas</h1>
        <p className="muted">
          Cada archivo importado es una carga. Solo cuentan en el panel las confirmadas.
        </p>
      </header>

      {batches.isPending && <p className="muted">Cargando cargas…</p>}
      <ErrorMessage error={batches.error} />

      {batches.isSuccess && items.length === 0 && (
        <div className="card empty-state">
          <h2>Aún no hay cargas</h2>
          <p className="muted">Las cargas aparecen aquí al importar un archivo de ventas.</p>
          {canImport(company) && (
            <Link to={`/empresas/${company.id}/importar`} className="btn btn-primary">Importar un archivo</Link>
          )}
        </div>
      )}

      {items.length > 0 && (
        <div className="stack">
          <div className="table-wrap">
            <table className="table table-records records-wide">
              <caption className="visually-hidden">Cargas</caption>
              <thead>
                <tr>
                  <th scope="col">Archivo</th>
                  <th scope="col">Estado</th>
                  <th scope="col">Subida</th>
                  <th scope="col">Datos</th>
                  <th scope="col" className="num">Filas importadas</th>
                </tr>
              </thead>
              <tbody>
                {items.map((batch) => {
                  const summary = batch.summary
                  return (
                    <tr key={batch.id}>
                      <td className="cell-title">
                        <Link to={`/empresas/${company.id}/cargas/${batch.id}`} className="batch-link">
                          {batch.source_filename}
                        </Link>
                        {batch.uploaded_with_key && (
                          <span className="muted small batch-key">Llegó por la clave «{batch.uploaded_with_key}»</span>
                        )}
                      </td>
                      <td className="cell-main"><span className={`badge ${STATUS_BADGE[batch.status]}`}>{BATCH_STATUS_LABELS[batch.status]}</span></td>
                      <td className="nowrap" data-label="Subida">{formatDateTime(batch.created_at, company.timezone)}</td>
                      <td className="nowrap" data-label="Datos">
                        {summary?.first_transaction && summary.last_transaction
                          ? `${formatDate(localDay(summary.first_transaction, company.timezone))} – ${formatDate(localDay(summary.last_transaction, company.timezone))}`
                          : '—'}
                      </td>
                      <td className="num" data-label="Filas importadas">{summary ? formatInteger(summary.rows_imported) : '—'}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          {batches.hasNextPage && (
            <div>
              <button type="button" className="btn btn-secondary" disabled={batches.isFetchingNextPage}
                      onClick={() => void batches.fetchNextPage()}>
                Ver más cargas
              </button>
            </div>
          )}
        </div>
      )}
    </>
  )
}
