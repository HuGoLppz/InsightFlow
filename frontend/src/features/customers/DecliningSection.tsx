/**
 * Los clientes que siguen comprando, pero menos que hace un año (D121), empezando por los que más
 * dinero han dejado de gastar.
 *
 * Mira los últimos 3 meses con ventas: el lugar elegido cuenta, pero el periodo no. Todas las
 * cifras llegan de la API.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, DecliningOrder } from '../../api/types'
import { useArrival } from '../../components/useArrival'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import { currencySign, formatAmount, formatDate, formatDateRange, formatPercentChange } from '../../format'
import { Change } from '../compare/Change'
import { placeOf, type Scope } from '../geography/usePlace'
import { CustomerName, useCustomerNames } from './CustomerNames'
import { useCustomerPath } from './customerLink'
import { options, t, txn } from '../../i18n'

const PAGE_SIZE = 10

const ORDERS = options<SortOption<DecliningOrder>, 'label' | 'noun'>([
  { id: 'change', label: 'Diferencia', noun: 'diferencia', type: 'number', first: 'asc' },
  { id: 'change_pct', label: 'Variación (%)', noun: 'variación en porcentaje', type: 'number', first: 'asc' },
  { id: 'customer', label: 'Cliente', noun: 'identificador', type: 'text' },
  { id: 'net_sales', label: 'Ahora', noun: 'ventas netas de ahora', type: 'number' },
  { id: 'previous', label: 'Hace un año', noun: 'ventas netas de hace un año', type: 'number' },
  { id: 'last_purchase', label: 'Última compra', noun: 'última compra', type: 'date' },
], 'label', 'noun')

export function DecliningSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const customerPath = useCustomerPath(company)
  const api = useApi()
  const id = `declining-${currency}`
  const sort = useSort('orden_menos', ORDERS, 'change')
  const { order, direction } = sort
  const place = placeOf(period)
  const declining = useInfiniteQuery({
    queryKey: ['declining-customers', company.id, currency, place, order, direction],
    queryFn: ({ pageParam }) => api.listDecliningCustomers(company.id, place, currency,
                                                           { order, direction, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const first = declining.data?.pages[0]
  const arrival = useArrival<HTMLElement>(id, first !== undefined)
  const items = declining.data?.pages.flatMap((page) => page.items) ?? []
  const names = useCustomerNames(company, items.map((c) => c.customer_ref))

  return (
    <section ref={arrival} aria-labelledby={id} className="stack-sm arrival" aria-busy={declining.isFetching}>
      <div className="section-head">
        <h3 id={id}>{t('Clientes que compran menos')}</h3>
        {first?.date_from && first.date_to && first.previous_from && first.previous_to && (
          <p className="muted small">
            {t('{now}, comparado con {before}.',
               { now: formatDateRange(first.date_from, first.date_to),
                 before: formatDateRange(first.previous_from, first.previous_to) })}
          </p>
        )}
      </div>
      <ErrorMessage error={declining.error} />
      {declining.isPending && <Loading shape="table" text={t('Buscando clientes…')} />}
      {first?.unavailable_reason && (
        <div className="notice">{t('Todavía no se puede saber: {reason}.', { reason: first.unavailable_reason })}</div>
      )}
      {first && first.total === 0 && !first.unavailable_reason && (
        <div className="notice">{t('Ningún cliente cumple la regla para estar en esta lista.')}</div>
      )}
      {first && first.total > 0 && (
        <>
          <p>
            {txn('<b>{n}</b> cliente sigue comprando, pero mucho menos que hace un año.',
                 '<b>{n}</b> clientes siguen comprando, pero mucho menos que hace un año.',
                 { n: first.total, b: (text) => <strong>{text}</strong> })}
          </p>
          <div className="table-wrap">
            <SortSelect sort={sort} what={t('clientes que compran menos en {currency}', { currency })} />
            <table className="table table-records records-wide">
              <caption>{t('Clientes que compran menos en {currency}, {order}', { currency, order: sort.caption })}</caption>
              <thead>
                <tr>
                  <SortHeader sort={sort} id="customer">{t('Cliente')}</SortHeader>
                  <SortHeader sort={sort} id="last_purchase">{t('Última compra')}</SortHeader>
                  <SortHeader sort={sort} id="previous" className="num">{t('Hace un año')}</SortHeader>
                  <SortHeader sort={sort} id="net_sales" className="num">{t('Ahora')}</SortHeader>
                  <SortHeader sort={sort} id="change_pct" className="num">{t('Variación (%)')}</SortHeader>
                  <SortHeader sort={sort} id="change" className="num">{t('Diferencia ({currency})', { currency })}</SortHeader>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => (
                  <tr key={c.customer_ref}>
                    <td className="cell-title"><Link to={customerPath(c.customer_ref, currency)}>{c.customer_ref}</Link><CustomerName names={names} code={c.customer_ref} /></td>
                    <td className="nowrap" data-label={t('Última compra')}>{formatDate(c.last_purchase)}</td>
                    <td className="num" data-label={t('Hace un año')}>{formatAmount(c.previous)}</td>
                    <td className="num" data-label={t('Ahora')}>{formatAmount(c.net_sales)}</td>
                    <td className="num" data-label={t('Variación (%)')}>{formatPercentChange(c.change_pct)}</td>
                    <td className="num cell-main" data-unit={currencySign(currency)}><Change change={c.change} pct={null} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {declining.hasNextPage && (
            <div>
              <button type="button" className="btn btn-secondary" disabled={declining.isFetchingNextPage}
                      aria-label={t('Ver más clientes que compran menos')}
                      onClick={() => void declining.fetchNextPage()}>
                {t('Ver más')}
              </button>
            </div>
          )}
        </>
      )}
      {first && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(first.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}
