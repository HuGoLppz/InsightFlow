/** Tarea 4.3: historial de cargas de la empresa, por páginas (T19, T29). */

import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDate, formatDateTime, formatInteger } from '../../format'
import { BATCH_STATUS_LABELS } from '../../labels'
import { canImport } from '../../permissions'
import { STATUS_BADGE } from './batchStatus'
import { localDay } from './dates'
import './Batches.css'
import { t } from '../../i18n'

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
      <PageHeader title={t('Cargas')}>
        <p>
          {t('Cada archivo importado es una carga. Solo cuentan en tus cifras las confirmadas.')}
        </p>
      </PageHeader>

      {batches.isPending && <Loading shape="rows" text={t('Cargando cargas…')} />}
      <ErrorMessage error={batches.error} />

      {batches.isSuccess && items.length === 0 && (
        <div className="card empty-state">
          <h2>{t('Aún no hay cargas')}</h2>
          <p className="muted">{t('Las cargas aparecen aquí al importar un archivo de ventas.')}</p>
          {canImport(company) && (
            <Link to={`/empresas/${company.id}/datos/importar`} className="btn btn-primary">{t('Importar un archivo')}</Link>
          )}
        </div>
      )}

      {items.length > 0 && (
        <div className="stack">
          <div className="table-wrap">
            <table className="table table-records records-wide">
              <caption className="visually-hidden">{t('Cargas')}</caption>
              <thead>
                <tr>
                  <th scope="col">{t('Archivo')}</th>
                  <th scope="col">{t('Estado')}</th>
                  <th scope="col">{t('Subida')}</th>
                  <th scope="col">{t('Datos')}</th>
                  <th scope="col" className="num">{t('Filas importadas')}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((batch) => {
                  const summary = batch.summary
                  return (
                    <tr key={batch.id}>
                      <td className="cell-title">
                        <Link to={`/empresas/${company.id}/datos/cargas/${batch.id}`} className="batch-link">
                          {batch.source_filename}
                        </Link>
                        {batch.uploaded_with_key && (
                          <span className="muted small batch-key">{t('Llegó por la clave «{key}»', { key: batch.uploaded_with_key })}</span>
                        )}
                      </td>
                      <td className="cell-main"><span className={`badge ${STATUS_BADGE[batch.status]}`}>{BATCH_STATUS_LABELS[batch.status]}</span></td>
                      <td className="nowrap" data-label={t('Subida')}>{formatDateTime(batch.created_at, company.timezone)}</td>
                      <td className="nowrap" data-label={t('Datos')}>
                        {summary?.first_transaction && summary.last_transaction
                          ? `${formatDate(localDay(summary.first_transaction, company.timezone))} – ${formatDate(localDay(summary.last_transaction, company.timezone))}`
                          : '—'}
                      </td>
                      <td className="num" data-label={t('Filas importadas')}>{summary ? formatInteger(summary.rows_imported) : '—'}</td>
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
                {t('Ver más cargas')}
              </button>
            </div>
          )}
        </div>
      )}
    </>
  )
}
