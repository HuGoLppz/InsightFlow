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
import { ErrorMessage } from '../../components/ErrorMessage'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import { formatAmount, formatDate, formatInteger, formatQuantity } from '../../format'
import type { Scope } from '../geography/usePlace'

const PAGE_SIZE = 20

const ORDERS: SortOption<StoppingOrder>[] = [
  { id: 'net_sales', label: 'Ventas en 12 meses', noun: 'ventas netas', type: 'number' },
  { id: 'name', label: 'Producto', noun: 'nombre', type: 'text' },
  { id: 'usual_interval', label: 'Se vendía', noun: 'días entre ventas', type: 'number' },
  { id: 'sale_days', label: 'Días de venta', noun: 'días de venta', type: 'number' },
  { id: 'last_sale', label: 'Última venta', noun: 'última venta', type: 'date' },
  { id: 'days_without', label: 'Lleva sin venderse', noun: 'días sin venderse', type: 'number' },
]

export function StoppingSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `stopping-${currency}`
  const sort = useSort('orden_parados', ORDERS, 'net_sales')
  const { order, direction } = sort
  const { country, region } = period
  const stopping = useInfiniteQuery({
    queryKey: ['stopping-products', company.id, currency, country, region, order, direction],
    queryFn: ({ pageParam }) => api.listStoppingProducts(company.id, { country, region }, currency,
                                                         { order, direction, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const first = stopping.data?.pages[0]
  const items = stopping.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={stopping.isFetching}>
      <div className="section-head">
        <h3 id={id}>Productos que se están parando</h3>
        {first?.last_day && (
          <p className="muted small">
            Con toda su historia hasta el {formatDate(first.last_day)}, el último día con ventas. No
            depende del periodo elegido arriba.
          </p>
        )}
      </div>
      <ErrorMessage error={stopping.error} />
      {stopping.isPending && <p className="muted">Buscando productos…</p>}
      {first && first.total === 0 && (
        <div className="notice">Ningún producto cumple la regla para estar en esta lista.</div>
      )}
      {first && first.total > 0 && (
        <>
          <p>
            <strong>{formatInteger(first.total)}</strong>{' '}
            {first.total === 1 ? 'producto se vendía' : 'productos se vendían'} con regularidad y{' '}
            {first.total === 1 ? 'lleva' : 'llevan'} sin venderse más del doble de lo habitual.
          </p>
          <div className="notice">
            El archivo no trae existencias: puede que se agotara o que se dejara de vender a propósito.
          </div>
          <div className="table-wrap">
            <SortSelect sort={sort} what={`productos que se paran en ${currency}`} />
            <table className="table table-records records-wide">
              <caption>Productos que se están parando en {currency}, {sort.caption}</caption>
              <thead>
                <tr>
                  <SortHeader sort={sort} id="name">Producto</SortHeader>
                  <SortHeader sort={sort} id="usual_interval">Se vendía</SortHeader>
                  <SortHeader sort={sort} id="sale_days" className="num">Días de venta</SortHeader>
                  <SortHeader sort={sort} id="last_sale">Última venta</SortHeader>
                  <SortHeader sort={sort} id="days_without" className="num">Lleva sin venderse</SortHeader>
                  <SortHeader sort={sort} id="net_sales" className="num">Ventas en 12 meses</SortHeader>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <tr key={p.product_ref}>
                    <td className="product-name cell-title">
                      {p.product_name ?? p.product_ref}
                      <small>{p.product_ref}</small>
                    </td>
                    <td className="nowrap" data-label="Se vendía">{every(p.usual_interval_days)}</td>
                    <td className="num" data-label="Días de venta">{formatInteger(p.sale_days)}</td>
                    <td className="nowrap" data-label="Última venta">{formatDate(p.last_sale)}</td>
                    <td className="num nowrap" data-label="Lleva sin venderse">{formatInteger(p.days_without)} días</td>
                    <td className="num cell-main" data-unit={currency}>{formatAmount(p.net_sales)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {stopping.hasNextPage && (
            <div>
              <button type="button" className="btn btn-secondary" disabled={stopping.isFetchingNextPage}
                      aria-label="Ver más productos que se están parando"
                      onClick={() => void stopping.fetchNextPage()}>
                Ver más
              </button>
            </div>
          )}
        </>
      )}
      {first && Object.keys(first.definitions).length > 0 && (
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
