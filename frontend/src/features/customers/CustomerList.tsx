/** Los clientes de una moneda, uno por fila, con su grupo (D52, D120, D128). */

import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import type { CompareQuery } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company, CustomerOrder, SegmentGroup } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { Loading } from '../../components/Loading'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import { currencySign, formatAmount, formatDate, formatInteger } from '../../format'
import { options, t } from '../../i18n'
import { ComparedCells, ComparedHeaders, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import type { Scope } from '../geography/usePlace'
import { ContactDownload } from './ContactDownload'
import { CustomerName, useCustomerNames } from './CustomerNames'
import { useCustomerPath } from './customerLink'

const PAGE_SIZE = 20

// D52. El título de la tabla dice en qué orden está. Las puntuaciones de las que salen los grupos
// van en la descarga, no en la pantalla (D132).
const ORDERS = options<SortOption<CustomerOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'orders', label: 'Pedidos', noun: 'pedidos', type: 'number' },
  { id: 'last_purchase', label: 'Última compra', noun: 'última compra', type: 'date' },
  { id: 'customer', label: 'Identificador', noun: 'identificador', type: 'text' },
  { id: 'recency', label: 'Días sin comprar', noun: 'días sin comprar', type: 'number', first: 'asc' },
], 'label', 'noun')

// Las exportaciones conservan sus órdenes de siempre (T55).
const EXPORT_ORDERS = ['net_sales', 'orders', 'last_purchase', 'customer', 'change'] as const

export function CustomerList({ company, period, compare, currency, groups, chosen }: {
  company: Company, period: Scope, compare: CompareQuery, currency: string,
  groups: SegmentGroup[], chosen: SegmentGroup | undefined,
}) {
  const customerPath = useCustomerPath(company)
  const api = useApi()
  const segment = chosen?.number
  const comparing = compare.compare !== undefined
  const sort = useSort<CustomerOrder>('orden', comparing ? [...ORDERS, CHANGE_SORT] : ORDERS, 'net_sales')
  const { order, direction } = sort
  const id = `customer-list-${currency}`
  const customers = useInfiniteQuery({
    queryKey: ['segment-customers', company.id, currency, period, segment, order, direction, compare],
    queryFn: ({ pageParam }) => api.listSegmentCustomers(company.id, period, currency, {
      segment, order, direction, cursor: pageParam, limit: PAGE_SIZE, ...compare,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = customers.data?.pages.flatMap((page) => page.items) ?? []
  const names = useCustomerNames(company, items.map((c) => c.customer_ref))
  const comparison = customers.data?.pages[0].comparison
  const withCompared = Boolean(comparison?.date_from)
  // Con uno elegido, todos son de ese.
  const withGroup = groups.length > 0 && !chosen
  const nameOf = new Map(groups.map((group) => [group.number, group.name]))

  return (
    <section aria-labelledby={id} className="stack-sm">
      <h3 id={id} className="visually-hidden">{t('Lista de clientes')}</h3>
      <ErrorMessage error={customers.error} />
      {!comparison?.date_from && <ComparisonNote comparison={comparison} />}
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('clientes en {currency}', { currency })} />
        <table className="table table-records records-wide only-main" aria-busy={customers.isFetching}>
          <caption>{t('Clientes en {currency}, {order}', { currency, order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="customer">{t('Cliente')}</SortHeader>
              {withGroup && <th scope="col">{t('Grupo')}</th>}
              <SortHeader sort={sort} id="last_purchase">{t('Última compra')}</SortHeader>
              <SortHeader sort={sort} id="recency" className="num">{t('Días sin comprar')}</SortHeader>
              <SortHeader sort={sort} id="orders" className="num">{t('Pedidos')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
              {withCompared && <ComparedHeaders sort={sort} />}
            </tr>
          </thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.customer_ref}>
                <td className="cell-title"><Link to={customerPath(c.customer_ref, currency)}>{c.customer_ref}</Link><CustomerName names={names} code={c.customer_ref} /></td>
                {withGroup && <td>{nameOf.get(c.segment ?? 0) ?? '—'}</td>}
                <td className="nowrap" data-label={t('Última compra')}>{c.last_purchase === null ? '—' : formatDate(c.last_purchase)}</td>
                <td className="num" data-label={t('Días sin comprar')}>{c.recency_days === null ? '—' : formatInteger(c.recency_days)}</td>
                <td className="num" data-label={t('Pedidos')}>{formatInteger(c.frequency)}</td>
                <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(c.monetary)}</td>
                {withCompared && <ComparedCells compared={c.compared} />}
              </tr>
            ))}
            {customers.isSuccess && items.length === 0 && (
              <tr><td colSpan={5 + (withGroup ? 1 : 0) + (withCompared ? 2 : 0)} className="muted">{t('No hay clientes que mostrar.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {customers.isPending && <Loading shape="table" text={t('Cargando clientes…')} />}
      {customers.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={customers.isFetchingNextPage}
                  onClick={() => void customers.fetchNextPage()}>
            {t('Ver más clientes')}
          </button>
        </div>
      )}
      {comparison?.date_from && <ComparisonNote comparison={comparison} />}
      {items.length > 0 && (
        <>
          <ExportButtons company={company} table="segments/customers" what={t('clientes en {currency}', { currency })}
                         scope={period} currency={currency}
                         query={{ order: EXPORT_ORDERS.find((one) => one === order), segment, ...compare }} />
          <ContactDownload company={company} list={{ kind: 'segment', scope: period, currency, segment }}
                           title={chosen ? t('Correos del grupo «{name}», para Mailchimp o Klaviyo', { name: chosen.name })
                             : t('Correos de los clientes de la lista, para Mailchimp o Klaviyo')} />
        </>
      )}
    </section>
  )
}
