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
import { formatDate, formatInteger } from '../../format'
import { localDay } from '../batches/dates'
import type { Period } from './period'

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
        <h2 id={titleId}>De dónde salen estos datos</h2>
        <p className="muted small">Solo cuentan las cargas confirmadas con ventas en el periodo.</p>
      </div>
      <ErrorMessage error={batches.error} />
      {batches.isSuccess && sources.length === 0 && (
        <p className="muted">Ninguna carga confirmada tiene datos en este periodo.</p>
      )}
      {sources.length > 0 && (
        <ul className="source-list">
          {sources.map(({ batch, summary, first, last }) => {
            const warnings = [
              [summary.lines_without_customer, 'líneas sin cliente', 'línea sin cliente'],
              [summary.possible_duplicates, 'posibles duplicados', 'posible duplicado'],
              [summary.cancellations_without_prior_sale, 'anulaciones sin venta previa', 'anulación sin venta previa'],
            ] as const
            return (
              <li key={batch.id} className="source">
                <div className="source-main">
                  <Link to={`/empresas/${company.id}/cargas/${batch.id}`} className="batch-link touch-link">
                    {batch.source_filename}
                  </Link>
                  <span className="muted small">
                    {batch.confirmed_at && <>Confirmada el {formatDate(localDay(batch.confirmed_at, company.timezone))} · </>}
                    datos del {formatDate(first)} al {formatDate(last)} ·{' '}
                    {formatInteger(summary.rows_imported)} filas importadas
                  </span>
                </div>
                <div className="source-warnings">
                  {warnings.filter(([count]) => count > 0).map(([count, plural, singular]) => (
                    <span key={plural} className="badge badge-warn">
                      {formatInteger(count)} {count === 1 ? singular : plural}
                    </span>
                  ))}
                </div>
              </li>
            )
          })}
        </ul>
      )}
      <p className="small">
        ¿No coincide con la cifra de tu programa?{' '}
        <Link to={`/empresas/${company.id}/cuadrar?desde=${period.from}&hasta=${period.to}`} className="touch-link">
          Cuadrar con tu programa
        </Link>
      </p>
      {pending > 0 && (
        <p className="notice">
          Hay {pending === 1 ? '1 carga pendiente' : `${pending} cargas pendientes`} de revisar: no
          cuentan hasta que se confirman. <Link to={`/empresas/${company.id}/cargas`}>Ver las cargas</Link>
        </p>
      )}
    </section>
  )
}
