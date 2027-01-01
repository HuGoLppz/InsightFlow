/**
 * Los productos que un cliente pedía con regularidad y ha dejado de pedir, aunque siga comprando
 * otras cosas (D121): los de todos los clientes, o los de uno en su ficha.
 *
 * Mira toda la historia hasta el último día con ventas: el lugar elegido cuenta, pero el periodo
 * no. Todas las cifras llegan de la API.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, DroppedOrder } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import { currencySign, formatAmount, formatDate, formatInteger } from '../../format'
import { placeOf, type Scope } from '../geography/usePlace'
import { useProductLink } from '../products/productLink'
import { CustomerName, useCustomerNames } from './CustomerNames'
import { useCustomerPath } from './customerLink'
import { every } from './every'
import { options, t, tn, txn } from '../../i18n'

const PAGE_SIZE = 10

const ORDERS = options<SortOption<DroppedOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Gasto en 12 meses', noun: 'gasto', type: 'number' },
  { id: 'name', label: 'Producto', noun: 'nombre', type: 'text' },
  { id: 'usual_interval', label: 'Lo pedía cada', noun: 'días entre compras', type: 'number' },
  { id: 'purchase_days', label: 'Días de compra', noun: 'días de compra', type: 'number' },
  { id: 'last_purchase', label: 'Última vez', noun: 'última vez', type: 'date' },
  { id: 'days_without', label: 'Lleva sin pedirlo', noun: 'días sin pedirlo', type: 'number' },
], 'label', 'noun')

const BY_CUSTOMER = options<SortOption<DroppedOrder>, 'label' | 'noun'>(
  [{ id: 'customer', label: 'Cliente', noun: 'identificador', type: 'text' }], 'label', 'noun')

export function DroppedProductsSection({ company, customer, period, currency }: {
  company: Company,
  /** Solo en su ficha: los de este cliente. */
  customer?: string,
  period: Scope, currency: string,
}) {
  const customerPath = useCustomerPath(company)
  const productLink = useProductLink(company)
  const api = useApi()
  const id = `dropped-${currency}`
  const sort = useSort<DroppedOrder>('orden_dejados', customer === undefined ? [...ORDERS, ...BY_CUSTOMER] : ORDERS, 'net_sales')
  const { order, direction } = sort
  const place = placeOf(period)
  const dropped = useInfiniteQuery({
    queryKey: ['dropped-products', company.id, currency, customer, place, order, direction],
    queryFn: ({ pageParam }) => api.listDroppedProducts(company.id, place, currency,
                                                        { customer, order, direction, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const first = dropped.data?.pages[0]
  const items = dropped.data?.pages.flatMap((page) => page.items) ?? []
  const names = useCustomerNames(company, customer === undefined ? items.map((p) => p.customer_ref) : [])
  const Title = customer === undefined ? 'h3' : 'h2'

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={dropped.isFetching}>
      <div className="section-head">
        <Title id={id}>{customer === undefined ? t('Productos que han dejado de pedir') : t('Lo que ha dejado de pedir')}</Title>
        {first?.last_day && (
          <p className="muted small">
            {t('Con toda la historia hasta el {date}, el último día con ventas. No depende del periodo elegido arriba.',
               { date: formatDate(first.last_day) })}
          </p>
        )}
      </div>
      <ErrorMessage error={dropped.error} />
      {dropped.isPending && <Loading shape="table" text={t('Buscando productos…')} />}
      {first && first.total === 0 && (
        <div className="notice">
          {customer === undefined ? t('Ningún cliente que siga comprando ha dejado de pedir un producto habitual.')
            : t('No ha dejado de pedir ningún producto habitual, o lleva demasiado sin comprar nada.')}
        </div>
      )}
      {first && first.total > 0 && (
        <>
          <p>
            {customer === undefined
              ? txn('<b>{n}</b> producto que un cliente pedía con regularidad y ya no pide, aunque sigue comprando otros.',
                    '<b>{n}</b> casos de un cliente que pedía un producto con regularidad y ya no lo pide, aunque sigue comprando otros.',
                    { n: first.total, b: (text) => <strong>{text}</strong> })
              : txn('<b>{n}</b> producto que pedía con regularidad y ya no pide, aunque sigue comprando otros.',
                    '<b>{n}</b> productos que pedía con regularidad y ya no pide, aunque sigue comprando otros.',
                    { n: first.total, b: (text) => <strong>{text}</strong> })}
          </p>
          <div className="table-wrap">
            <SortSelect sort={sort} what={t('productos que han dejado de pedir en {currency}', { currency })} />
            <table className="table table-records records-wide">
              <caption>{t('Productos que han dejado de pedir en {currency}, {order}', { currency, order: sort.caption })}</caption>
              <thead>
                <tr>
                  <SortHeader sort={sort} id="name">{t('Producto')}</SortHeader>
                  {customer === undefined && <SortHeader sort={sort} id="customer">{t('Cliente')}</SortHeader>}
                  <SortHeader sort={sort} id="usual_interval">{t('Lo pedía')}</SortHeader>
                  <SortHeader sort={sort} id="purchase_days" className="num">{t('Días de compra')}</SortHeader>
                  <SortHeader sort={sort} id="last_purchase">{t('Última vez')}</SortHeader>
                  <SortHeader sort={sort} id="days_without" className="num">{t('Lleva sin pedirlo')}</SortHeader>
                  <SortHeader sort={sort} id="net_sales" className="num">{t('Gasto en 12 meses ({currency})', { currency })}</SortHeader>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <tr key={JSON.stringify([p.customer_ref, p.product_ref])}>
                    <td className="product-name cell-title">
                      <Link to={productLink(p.product_ref, p.product_name, currency)}>{p.product_name ?? p.product_ref}</Link>
                      {p.product_name !== null && <small>{p.product_ref}</small>}
                    </td>
                    {customer === undefined && (
                      <td data-label={t('Cliente')}>
                        <Link to={customerPath(p.customer_ref, currency)}>{p.customer_ref}</Link><CustomerName names={names} code={p.customer_ref} />
                      </td>
                    )}
                    <td className="nowrap" data-label={t('Lo pedía')}>{every(p.usual_interval_days)}</td>
                    <td className="num" data-label={t('Días de compra')}>{formatInteger(p.purchase_days)}</td>
                    <td className="nowrap" data-label={t('Última vez')}>{formatDate(p.last_purchase)}</td>
                    <td className="num nowrap" data-label={t('Lleva sin pedirlo')}>{tn('{n} días', '{n} días', { n: p.days_without })}</td>
                    <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(p.net_sales)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {dropped.hasNextPage && (
            <div>
              <button type="button" className="btn btn-secondary" disabled={dropped.isFetchingNextPage}
                      aria-label={t('Ver más productos que han dejado de pedir')}
                      onClick={() => void dropped.fetchNextPage()}>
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
