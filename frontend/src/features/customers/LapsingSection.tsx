/**
 * Los clientes que compraban con regularidad y han dejado de hacerlo (IMPROVEMENTS.md,
 * mejora 9; D76), con los números que explican por qué está cada uno.
 *
 * Mira toda la historia hasta el último día con ventas: el lugar elegido cuenta, pero el
 * periodo no. Todas las cifras llegan de la API.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatInteger, formatQuantity } from '../../format'
import type { Scope } from '../geography/usePlace'
import { customerPath } from './customerLink'

const PAGE_SIZE = 20

export function LapsingSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `lapsing-${currency}`
  const { country, region } = period
  const lapsing = useInfiniteQuery({
    queryKey: ['lapsing-customers', company.id, currency, country, region],
    queryFn: ({ pageParam }) => api.listLapsingCustomers(company.id, { country, region }, currency,
                                                         { cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const first = lapsing.data?.pages[0]
  const items = lapsing.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={lapsing.isFetching}>
      <div className="section-head">
        <h3 id={id}>Clientes que se están perdiendo</h3>
        {first?.last_day && (
          <p className="muted small">
            Con toda su historia hasta el {formatDate(first.last_day)}, el último día con ventas. No
            depende del periodo elegido arriba.
          </p>
        )}
      </div>
      <ErrorMessage error={lapsing.error} />
      {lapsing.isPending && <p className="muted">Buscando clientes…</p>}
      {first && first.total === 0 && (
        <div className="notice">Ningún cliente cumple la regla para estar en esta lista.</div>
      )}
      {first && first.total > 0 && (
        <>
          <p>
            <strong>{formatInteger(first.total)}</strong>{' '}
            {first.total === 1 ? 'cliente compraba' : 'clientes compraban'} con regularidad y{' '}
            {first.total === 1 ? 'lleva' : 'llevan'} sin comprar más del doble de lo habitual.
          </p>
          <div className="table-wrap">
            <table className="table table-records records-wide">
              <caption>Clientes que se están perdiendo en {currency}, de más a menos gasto</caption>
              <thead>
                <tr>
                  <th scope="col">Cliente</th>
                  <th scope="col">Compraba</th>
                  <th scope="col" className="num">Días de compra</th>
                  <th scope="col">Última compra</th>
                  <th scope="col" className="num">Lleva sin comprar</th>
                  <th scope="col" className="num">Gasto en 12 meses ({currency})</th>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => (
                  <tr key={c.customer_ref}>
                    <td className="cell-title"><Link to={customerPath(company, c.customer_ref, currency, period)}>{c.customer_ref}</Link></td>
                    <td className="nowrap" data-label="Compraba">{every(c.usual_interval_days)}</td>
                    <td className="num" data-label="Días de compra">{formatInteger(c.purchase_days)}</td>
                    <td className="nowrap" data-label="Última compra">{formatDate(c.last_purchase)}</td>
                    <td className="num nowrap" data-label="Lleva sin comprar">{formatInteger(c.days_without)} días</td>
                    <td className="num cell-main" data-unit={currency}>{formatAmount(c.net_sales)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {lapsing.hasNextPage && (
            <div>
              <button type="button" className="btn btn-secondary" disabled={lapsing.isFetchingNextPage}
                      aria-label="Ver más clientes que se están perdiendo"
                      onClick={() => void lapsing.fetchNextPage()}>
                Ver más
              </button>
            </div>
          )}
        </>
      )}
      {first && (
        <details className="kpi-definition">
          <summary>¿Cómo se calcula?</summary>
          {Object.values(first.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function every(interval: string): string {
  return Number(interval) === 1 ? 'cada día' : `cada ${formatQuantity(interval)} días`
}
