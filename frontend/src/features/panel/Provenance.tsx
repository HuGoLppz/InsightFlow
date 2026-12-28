/**
 * Tarea 4.6: de dónde salen las cifras del panel (T31).
 *
 * Las cargas confirmadas cuyas fechas se solapan con el periodo, con los avisos
 * que ya calculó el importador. No se recalcula nada.
 */

import { useQuery } from '@tanstack/react-query'
import { useId } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Batch, Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDate } from '../../format'
import { localDay } from '../batches/dates'
import type { Period } from './period'
import { t, tn, txn } from '../../i18n'

const PAGE_SIZE = 200

export function Provenance({ company, period }: { company: Company, period: Period }) {
  const api = useApi()
  const titleId = useId()
  const batches = useQuery({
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

  const sources = (batches.data ?? []).flatMap((batch) => {
    const summary = batch.summary
    if (batch.status !== 'confirmed' || !summary?.first_transaction || !summary.last_transaction) return []
    const first = localDay(summary.first_transaction, company.timezone)
    const last = localDay(summary.last_transaction, company.timezone)
    return first <= period.to && last >= period.from ? [{ batch, summary, first, last }] : []
  })
  const pending = (batches.data ?? []).filter((b) => b.status === 'pending_review').length

  return (
    <section className="card stack provenance" aria-labelledby={titleId}>
      <div>
        <h2 id={titleId}>{t('De dónde salen estos datos')}</h2>
        <p className="muted small">{t('Solo cuentan las cargas confirmadas con ventas en el periodo.')}</p>
      </div>
      <ErrorMessage error={batches.error} />
      {batches.isSuccess && sources.length === 0 && (
        <p className="muted">{t('Ninguna carga confirmada tiene datos en este periodo.')}</p>
      )}
      {sources.length > 0 && (
        <ul className="source-list">
          {sources.map(({ batch, summary, first, last }) => {
            const warnings = [
              { id: 'customer', count: summary.lines_without_customer,
                text: tn('{n} línea sin cliente', '{n} líneas sin cliente', { n: summary.lines_without_customer }) },
              { id: 'duplicate', count: summary.possible_duplicates,
                text: tn('{n} posible duplicado', '{n} posibles duplicados', { n: summary.possible_duplicates }) },
              { id: 'sale', count: summary.cancellations_without_prior_sale,
                text: tn('{n} anulación sin venta previa', '{n} anulaciones sin venta previa',
                         { n: summary.cancellations_without_prior_sale }) },
            ]
            return (
              <li key={batch.id} className="source">
                <div className="source-main">
                  <Link to={`/empresas/${company.id}/datos/cargas/${batch.id}`} className="batch-link touch-link">
                    {batch.source_filename}
                  </Link>
                  <span className="muted small">
                    {batch.confirmed_at && <>{t('Confirmada el {date}', { date: formatDate(localDay(batch.confirmed_at, company.timezone)) })} · </>}
                    {t('datos del {from} al {to}', { from: formatDate(first), to: formatDate(last) })} ·{' '}
                    {tn('{n} filas importadas', '{n} filas importadas', { n: summary.rows_imported })}
                  </span>
                </div>
                <div className="source-warnings">
                  {warnings.filter(({ count }) => count > 0).map(({ id, text }) => (
                    <span key={id} className="badge badge-warn">{text}</span>
                  ))}
                </div>
              </li>
            )
          })}
        </ul>
      )}
      <p className="small">
        {t('¿No coincide con la cifra de tu programa?')}{' '}
        <Link to={`/empresas/${company.id}/datos/cuadrar?desde=${period.from}&hasta=${period.to}`} className="touch-link">
          {t('Cuadrar con tu programa')}
        </Link>
      </p>
      {pending > 0 && (
        <p className="notice">
          {txn('Hay {n} carga pendiente de revisar: no cuentan hasta que se confirman. <a>Ver las cargas</a>',
               'Hay {n} cargas pendientes de revisar: no cuentan hasta que se confirman. <a>Ver las cargas</a>',
               { n: pending, a: (text) => <Link to={`/empresas/${company.id}/datos/cargas`}>{text}</Link> })}
        </p>
      )}
    </section>
  )
}
