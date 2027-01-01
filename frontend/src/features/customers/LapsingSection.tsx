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
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import type { LapsingOrder, Company } from '../../api/types'
import { useArrival } from '../../components/useArrival'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { currencySign, formatAmount, formatDate, formatInteger } from '../../format'
import { placeOf, type Scope } from '../geography/usePlace'
import { ContactDownload } from './ContactDownload'
import { CustomerName, useCustomerNames } from './CustomerNames'
import { useCustomerPath } from './customerLink'
import { every } from './every'
import { t, options, tn, txn } from '../../i18n'

const PAGE_SIZE = 10

const ORDERS = options<SortOption<LapsingOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Gasto en 12 meses', noun: 'gasto', type: 'number' },
  { id: 'customer', label: 'Cliente', noun: 'identificador', type: 'text' },
  { id: 'usual_interval', label: 'Compraba cada', noun: 'días entre compras', type: 'number' },
  { id: 'purchase_days', label: 'Días de compra', noun: 'días de compra', type: 'number' },
  { id: 'last_purchase', label: 'Última compra', noun: 'última compra', type: 'date' },
  { id: 'days_without', label: 'Lleva sin comprar', noun: 'días sin comprar', type: 'number' },
], 'label', 'noun')

export function LapsingSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const customerPath = useCustomerPath(company)
  const api = useApi()
  const id = `lapsing-${currency}`
  const sort = useSort('orden_perdidos', ORDERS, 'net_sales')
  const { order, direction } = sort
  const place = placeOf(period)
  const lapsing = useInfiniteQuery({
    queryKey: ['lapsing-customers', company.id, currency, place, order, direction],
    queryFn: ({ pageParam }) => api.listLapsingCustomers(company.id, place, currency,
                                                         { order, direction, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const first = lapsing.data?.pages[0]
  const arrival = useArrival<HTMLElement>(id, first !== undefined)
  const items = lapsing.data?.pages.flatMap((page) => page.items) ?? []
  const names = useCustomerNames(company, items.map((c) => c.customer_ref))

  return (
    <section ref={arrival} aria-labelledby={id} className="stack-sm arrival" aria-busy={lapsing.isFetching}>
      <div className="section-head">
        <h3 id={id}>{t('Clientes que se están perdiendo')}</h3>
        {first?.last_day && (
          <p className="muted small">
            {t('Con toda su historia hasta el {date}, el último día con ventas.',
               { date: formatDate(first.last_day) })}
          </p>
        )}
      </div>
      <ErrorMessage error={lapsing.error} />
      {lapsing.isPending && <Loading shape="table" text={t('Buscando clientes…')} />}
      {first && first.total === 0 && (
        <div className="notice">{t('Ningún cliente cumple la regla para estar en esta lista.')}</div>
      )}
      {first && first.total > 0 && (
        <>
          <p>
            {txn('<b>{n}</b> cliente compraba con regularidad y lleva sin comprar más del doble de lo habitual.',
                 '<b>{n}</b> clientes compraban con regularidad y llevan sin comprar más del doble de lo habitual.',
                 { n: first.total, b: (text) => <strong>{text}</strong> })}
          </p>
          <div className="table-wrap">
            <SortSelect sort={sort} what={t('clientes que se pierden en {currency}', { currency })} />
            <table className="table table-records records-wide">
              <caption>{t('Clientes que se están perdiendo en {currency}, {order}', { currency, order: sort.caption })}</caption>
              <thead>
                <tr>
                  <SortHeader sort={sort} id="customer">{t('Cliente')}</SortHeader>
                  <SortHeader sort={sort} id="usual_interval">{t('Compraba')}</SortHeader>
                  <SortHeader sort={sort} id="purchase_days" className="num">{t('Días de compra')}</SortHeader>
                  <SortHeader sort={sort} id="last_purchase">{t('Última compra')}</SortHeader>
                  <SortHeader sort={sort} id="days_without" className="num">{t('Lleva sin comprar')}</SortHeader>
                  <SortHeader sort={sort} id="net_sales" className="num">{t('Gasto en 12 meses ({currency})', { currency })}</SortHeader>
                </tr>
              </thead>
              <tbody>
                {items.map((c) => (
                  <tr key={c.customer_ref}>
                    <td className="cell-title"><Link to={customerPath(c.customer_ref, currency)}>{c.customer_ref}</Link><CustomerName names={names} code={c.customer_ref} /></td>
                    <td className="nowrap" data-label={t('Compraba')}>{every(c.usual_interval_days)}</td>
                    <td className="num" data-label={t('Días de compra')}>{formatInteger(c.purchase_days)}</td>
                    <td className="nowrap" data-label={t('Última compra')}>{formatDate(c.last_purchase)}</td>
                    <td className="num nowrap" data-label={t('Lleva sin comprar')}>{tn('{n} días', '{n} días', { n: c.days_without })}</td>
                    <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(c.net_sales)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {lapsing.hasNextPage && (
            <div>
              <button type="button" className="btn btn-secondary" disabled={lapsing.isFetchingNextPage}
                      aria-label={t('Ver más clientes que se están perdiendo')}
                      onClick={() => void lapsing.fetchNextPage()}>
                {t('Ver más')}
              </button>
            </div>
          )}
          <ContactDownload company={company} list={{ kind: 'lapsing', place, currency }}
                           title={t('Correos de los clientes que se están perdiendo, para Mailchimp o Klaviyo')} />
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
