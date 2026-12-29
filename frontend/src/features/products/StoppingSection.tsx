/**
 * Los productos que se vendían con regularidad y han dejado de venderse (IMPROVEMENTS.md,
 * mejora 28; D83), con los números que explican por qué está cada uno.
 *
 * Mira toda la historia hasta el último día con ventas: el lugar elegido cuenta, pero el
 * periodo no. Todas las cifras llegan de la API.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, StoppingOrder } from '../../api/types'
import { useArrival } from '../../components/useArrival'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import { formatAmount, formatDate, formatInteger, formatQuantity } from '../../format'
import { placeOf, type Scope } from '../geography/usePlace'
import { usePicked } from './picked'
import { PickLink } from './PickedLayout'
import { t, options, tn, txn } from '../../i18n'

const PAGE_SIZE = 20

const ORDERS = options<SortOption<StoppingOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas en 12 meses', noun: 'ventas netas', type: 'number' },
  { id: 'name', label: 'Producto', noun: 'nombre', type: 'text' },
  { id: 'usual_interval', label: 'Se vendía', noun: 'días entre ventas', type: 'number' },
  { id: 'sale_days', label: 'Días de venta', noun: 'días de venta', type: 'number' },
  { id: 'last_sale', label: 'Última venta', noun: 'última venta', type: 'date' },
  { id: 'days_without', label: 'Lleva sin venderse', noun: 'días sin venderse', type: 'number' },
], 'label', 'noun')

export function StoppingSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const { of, to } = usePicked()
  const picked = of('producto', currency)
  const id = `stopping-${currency}`
  const sort = useSort('orden_parados', ORDERS, 'net_sales')
  const { order, direction } = sort
  const place = placeOf(period)
  const stopping = useInfiniteQuery({
    queryKey: ['stopping-products', company.id, currency, place, order, direction],
    queryFn: ({ pageParam }) => api.listStoppingProducts(company.id, place, currency,
                                                         { order, direction, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const first = stopping.data?.pages[0]
  const arrival = useArrival<HTMLElement>(id, first !== undefined)
  const items = stopping.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <section ref={arrival} aria-labelledby={id} className="stack-sm arrival" aria-busy={stopping.isFetching}>
      <div className="section-head">
        <h3 id={id}>{t('Productos que se están parando')}</h3>
        {first?.last_day && (
          <p className="muted small">
            {t('Con toda su historia hasta el {date}, el último día con ventas. No depende del periodo elegido arriba.',
               { date: formatDate(first.last_day) })}
          </p>
        )}
      </div>
      <ErrorMessage error={stopping.error} />
      {stopping.isPending && <p className="muted">{t('Buscando productos…')}</p>}
      {first && first.total === 0 && (
        <div className="notice">{t('Ningún producto cumple la regla para estar en esta lista.')}</div>
      )}
      {first && first.total > 0 && (
        <>
          <p>
            {txn('<b>{n}</b> producto se vendía con regularidad y lleva sin venderse más del doble de lo habitual.',
                 '<b>{n}</b> productos se vendían con regularidad y llevan sin venderse más del doble de lo habitual.',
                 { n: first.total, b: (text) => <strong>{text}</strong> })}
          </p>
          <div className="notice">
            {t('Puede que se agotara o que se dejara de vender a propósito. Si subes tus existencias, lo ves al elegirlo.')}
          </div>
          <div className="table-wrap">
            <SortSelect sort={sort} what={t('productos que se paran en {currency}', { currency })} />
            <table className="table table-records records-wide">
              <caption>{t('Productos que se están parando en {currency}, {order}', { currency, order: sort.caption })}</caption>
              <thead>
                <tr>
                  <SortHeader sort={sort} id="name">{t('Producto')}</SortHeader>
                  <SortHeader sort={sort} id="usual_interval">{t('Se vendía')}</SortHeader>
                  <SortHeader sort={sort} id="sale_days" className="num">{t('Días de venta')}</SortHeader>
                  <SortHeader sort={sort} id="last_sale">{t('Última venta')}</SortHeader>
                  <SortHeader sort={sort} id="days_without" className="num">{t('Lleva sin venderse')}</SortHeader>
                  <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas en 12 meses')}</SortHeader>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <tr key={p.product_ref} className={picked?.key === p.product_ref ? 'row-selected' : undefined}>
                    <td className="product-name cell-title">
                      <PickLink to={to('producto', p.product_ref, p.product_name, currency, 'parados')}
                                current={picked?.key === p.product_ref}>
                        {p.product_name ?? p.product_ref}
                      </PickLink>
                      <small>{p.product_ref}</small>
                    </td>
                    <td className="nowrap" data-label={t('Se vendía')}>{every(p.usual_interval_days)}</td>
                    <td className="num" data-label={t('Días de venta')}>{formatInteger(p.sale_days)}</td>
                    <td className="nowrap" data-label={t('Última venta')}>{formatDate(p.last_sale)}</td>
                    <td className="num nowrap" data-label={t('Lleva sin venderse')}>{tn('{n} días', '{n} días', { n: p.days_without })}</td>
                    <td className="num cell-main" data-unit={currency}>{formatAmount(p.net_sales)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {stopping.hasNextPage && (
            <div>
              <button type="button" className="btn btn-secondary" disabled={stopping.isFetchingNextPage}
                      aria-label={t('Ver más productos que se están parando')}
                      onClick={() => void stopping.fetchNextPage()}>
                {t('Ver más')}
              </button>
            </div>
          )}
        </>
      )}
      {first && Object.keys(first.definitions).length > 0 && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(first.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function every(interval: string): string {
  return Number(interval) === 1 ? t('cada día') : t('cada {days} días', { days: formatQuantity(interval) })
}
