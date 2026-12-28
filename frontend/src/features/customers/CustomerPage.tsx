/**
 * La ficha de un cliente (IMPROVEMENTS.md, mejora 2; D73): sus cifras, su segmento, su
 * evolución, sus productos y sus documentos, en una moneda.
 *
 * Se abre con toda su historia, y se puede acotar. El segmento es siempre el del periodo de
 * «Clientes», que va en la dirección. Todas las cifras llegan de la API.
 */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import type { Company, CustomerDetail , DocumentOrder, ProductOrder } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { formatAmount, formatDate, formatDateRange, formatInteger, formatQuantity } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { usePlace, type Scope } from '../geography/usePlace'
import { DroppedProductsSection } from './DroppedProductsSection'
import { MergedCodes } from '../merges/MergedCodes'
import { KpiTile, type KpiKind } from '../panel/KpiTile'
import { FilterBar } from '../panel/FilterBar'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, presetPeriod, type Granularity } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { customersPath, periodInAddress } from './customerLink'
import '../batches/Batches.css'
import '../panel/Panel.css'
import '../geography/Analysis.css'
import './Customers.css'
import { t, options, tx, txn } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

const PAGE_SIZE = 20
const KINDS: KpiKind[] = ['net_sales', 'orders', 'units', 'average_order_value']

export function CustomerPage({ company }: { company: Company }) {
  const api = useApi()
  const [params] = useSearchParams()
  const customer = params.get('cliente')
  const currency = params.get('moneda')
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })
  const { first_day: first, last_day: last } = coverage.data ?? {}

  if (!customer || !currency) {
    return (
      <>
        <header className="page-header"><h1>{t('Ficha de cliente')}</h1></header>
        <p className="notice">
          {tx('Falta el cliente. Elígelo en la lista de <a>Clientes</a>.',
              { a: (text) => <Link to={`/empresas/${company.id}/clientes`}>{text}</Link> })}
        </p>
      </>
    )
  }
  return (
    <>
      {coverage.isPending && <p className="muted">{t('Cargando…')}</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (first && last
        ? <CustomerBody key={customer} company={company} customer={customer} currency={currency}
                        first={first} last={last} />
        : <NoSales company={company} />)}
    </>
  )
}

function CustomerBody({ company, customer, currency, first, last }: {
  company: Company, customer: string, currency: string, first: string, last: string,
}) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const [place, setPlace] = usePlace()
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  const periodState = usePeriod({ first, last }, 'all', () => setChosenGranularity(null))
  const period: Scope = { ...periodState.period, ...place }
  const granularity = chosenGranularity ?? autoGranularity(period)
  // Sin periodo en la dirección, el de «Clientes» al abrirla (D28).
  const listPeriod = periodInAddress(params) ?? presetPeriod('last12m', { first, last })
  const listScope: Scope = { ...listPeriod, ...place }
  const detail = useQuery({
    queryKey: ['customer', company.id, customer, currency, period, granularity],
    queryFn: () => api.getCustomer(company.id, period, currency, customer, granularity),
    placeholderData: keepPreviousData,
  })
  const data = detail.data
  // Con el código de un cliente unido a otro (D118), la ficha es la del principal.
  const shown = data && !detail.isPlaceholderData ? data.customer_ref : customer

  function setCurrency(value: string) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set('moneda', value)
      return next
    })
  }

  return (
    <>
      <header className="page-header">
        <Link to={customersPath(company, listScope)} className="back-link">← {t('Clientes')}</Link>
        <h1 className="customer-title">{t('Cliente {ref}', { ref: shown })}</h1>
        <p className="muted">{t('Sus ventas confirmadas en {name}.', { name: company.name })}</p>
        <MergedCodes company={company} kind="customer" code={customer} />
      </header>
      <div className="stack panel">
        <FilterBar state={periodState}>
          <PlaceFilter company={company} period={period} value={place} onChange={setPlace} />
          {data && data.currencies.length > 1 && (
            <SegmentedField label={t('Moneda')} options={data.currencies.map((code) => ({ id: code, label: code }))}
                            value={currency} onChange={setCurrency} />
          )}
        </FilterBar>
        <ErrorMessage error={detail.error} />
        {!data && detail.isPending && <p className="muted">{t('Cargando la ficha…')}</p>}
        {data && !detail.isError && (
          <div className="stack panel-summary" aria-busy={detail.isFetching}>
            <p className="period-summary">
              <strong>{formatDateRange(data.date_from, data.date_to)}</strong>
              <PlaceSummary company={company} period={period} place={place} />
            </p>
            <div className="currency-block">
              <div className="kpi-grid">
                {KINDS.map((kind) => (
                  <KpiTile key={kind} kind={kind} currency={data.currency} current={data.indicators[kind]}
                           definition={data.definitions[kind]} />
                ))}
              </div>
            </div>
            <Purchases detail={data} />
            <SegmentCard company={company} customer={customer} currency={currency} scope={listScope} />
            <Suspense fallback={<div className="card chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
              <EvolutionChart
                currency={data.currency} series={data} period={{ from: data.date_from, to: data.date_to }}
                granularity={data.granularity as Granularity} onGranularity={setChosenGranularity}
                definition={undefined} loading={detail.isFetching} error={null} />
            </Suspense>
            <ProductTable company={company} customer={customer} currency={currency} period={period} />
            <DroppedProductsSection company={company} customer={shown} currency={currency} period={period} />
            <DocumentTable company={company} customer={customer} currency={currency} period={period} />
            <Definitions definitions={data.definitions} />
          </div>
        )}
      </div>
    </>
  )
}

function Purchases({ detail }: { detail: CustomerDetail }) {
  if (!detail.last_purchase || detail.recency_days === null || !detail.first_purchase) {
    return <div className="notice">{t('No hizo ninguna compra en {currency} en este periodo.', { currency: detail.currency })}</div>
  }
  return (
    <p>
      {txn('Última compra: <b>{date}</b> ({n} día antes del final del periodo).',
           'Última compra: <b>{date}</b> ({n} días antes del final del periodo).',
           { n: detail.recency_days, date: formatDate(detail.last_purchase), b: (text) => <strong>{text}</strong> })}{' '}
      {t('Primera del periodo: {date}.', { date: formatDate(detail.first_purchase) })}
    </p>
  )
}

/** Su segmento y sus puntuaciones en el periodo de «Clientes», no en el de la ficha. */
function SegmentCard({ company, customer, currency, scope }: {
  company: Company, customer: string, currency: string, scope: Scope,
}) {
  const api = useApi()
  const segment = useQuery({
    queryKey: ['customer-segment', company.id, customer, currency, scope],
    queryFn: () => api.getCustomerSegment(company.id, scope, currency, customer),
  })
  const row = segment.data?.customer

  return (
    <section className="card customer-segment" aria-labelledby="customer-segment-title">
      <h2 id="customer-segment-title">{row?.segment ? t('Segmento {number}', { number: row.segment }) : t('Segmento')}</h2>
      <ErrorMessage error={segment.error} />
      {segment.isPending && <p className="muted">{t('Calculando el segmento…')}</p>}
      {row && (
        <p>
          {tx('Puntuaciones de 1 a 5: recencia <b>{r}</b>, frecuencia <b>{f}</b> y valor <b>{m}</b>.',
              { r: row.r_score ?? '', f: row.f_score ?? '', m: row.m_score ?? '', b: (text) => <strong>{text}</strong> })}
        </p>
      )}
      {segment.data?.reason && <p>{row ? t('Sin segmento: {reason}.', { reason: segment.data.reason })
        : t('Sin puntuaciones ni segmento: {reason}.', { reason: segment.data.reason })}</p>}
      <p className="muted small">
        {t('Es el del periodo elegido en «Clientes», del {from} al {to}', { from: formatDate(scope.from), to: formatDate(scope.to) })}
        <PlaceSummary company={company} period={scope} place={scope} />. {t('No cambia con el periodo de esta ficha.')}
      </p>
    </section>
  )
}

const PRODUCT_ORDERS = options<SortOption<ProductOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'units', label: 'Unidades', noun: 'unidades', type: 'number' },
  { id: 'name', label: 'Producto', noun: 'nombre', type: 'text' },
], 'label', 'noun')

const DOCUMENT_ORDERS = options<SortOption<DocumentOrder>, 'label' | 'noun'>([
  { id: 'date', label: 'Fecha', noun: 'fecha', type: 'date' },
  { id: 'document', label: 'Documento', noun: 'número de documento', type: 'text' },
  { id: 'kind', label: 'Tipo', noun: 'tipo', type: 'number' },
  { id: 'lines', label: 'Líneas', noun: 'líneas', type: 'number' },
  { id: 'units', label: 'Unidades', noun: 'unidades', type: 'number' },
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
], 'label', 'noun')

type TableProps = { company: Company, customer: string, currency: string, period: Scope }

function ProductTable({ company, customer, currency, period }: TableProps) {
  const api = useApi()
  const sort = useSort('orden', PRODUCT_ORDERS, 'net_sales')
  const { order, direction } = sort
  const products = useInfiniteQuery({
    queryKey: ['customer-products', company.id, customer, currency, period, order, direction],
    queryFn: ({ pageParam }) => api.listCustomerProducts(company.id, period, currency, customer,
                                                         { order, direction, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const items = products.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <div className="stack-sm">
      <ErrorMessage error={products.error} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('productos que ha comprado')} />
        <table className="table table-records" aria-busy={products.isFetching}>
          <caption>{t('Productos que ha comprado, {order}', { order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="name">{t('Producto')}</SortHeader>
              <SortHeader sort={sort} id="units" className="num">{t('Unidades')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas ({currency})', { currency })}</SortHeader>
            </tr>
          </thead>
          <tbody>
            {items.map((p) => (
              <tr key={p.product_ref}>
                <td className="product-name cell-title">{p.product_name ?? p.product_ref}<small>{p.product_ref}</small></td>
                <td className="num" data-label={t('Unidades')}>{p.units === null ? '—' : formatQuantity(p.units)}</td>
                <td className="num cell-main" data-unit={currency}>{formatAmount(p.net_sales)}</td>
              </tr>
            ))}
            {products.isSuccess && items.length === 0 && (
              <tr><td colSpan={3} className="muted">{t('No hay productos en este periodo.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <More query={products} label={t('Ver más productos')} />
    </div>
  )
}

function DocumentTable({ company, customer, currency, period }: TableProps) {
  const api = useApi()
  const sort = useSort('orden_documentos', DOCUMENT_ORDERS, 'date')
  const { order, direction } = sort
  const documents = useInfiniteQuery({
    queryKey: ['customer-documents', company.id, customer, currency, period, order, direction],
    queryFn: ({ pageParam }) => api.listCustomerDocuments(company.id, period, currency, customer,
                                                          { order, direction, cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const items = documents.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <div className="stack-sm">
      <ErrorMessage error={documents.error} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('pedidos y devoluciones')} />
        <table className="table table-records" aria-busy={documents.isFetching}>
          <caption>{t('Pedidos y devoluciones, {order}', { order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="document">{t('Documento')}</SortHeader>
              <SortHeader sort={sort} id="date">{t('Fecha')}</SortHeader>
              <SortHeader sort={sort} id="kind">{t('Tipo')}</SortHeader>
              <SortHeader sort={sort} id="lines" className="num">{t('Líneas')}</SortHeader>
              <SortHeader sort={sort} id="units" className="num">{t('Unidades')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas ({currency})', { currency })}</SortHeader>
            </tr>
          </thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.document_id === null ? 'none' : `id:${d.document_id}`}>
                <td className="cell-title">{d.document_id ?? t('Sin número de documento')}</td>
                <td className="nowrap">{d.day ? formatDate(d.day) : t('Varias')}</td>
                <td>{kindOf(d)}</td>
                <td className="num" data-label={t('Líneas')}>{formatInteger(d.lines)}</td>
                <td className="num" data-label={t('Unidades')}>{d.units === null ? '—' : formatQuantity(d.units)}</td>
                <td className="num cell-main" data-unit={currency}>{formatAmount(d.net_sales)}</td>
              </tr>
            ))}
            {documents.isSuccess && items.length === 0 && (
              <tr><td colSpan={6} className="muted">{t('No hay documentos en este periodo.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <More query={documents} label={t('Ver más documentos')} />
    </div>
  )
}

function kindOf(document: { document_id: string | null, is_order: boolean }): string {
  if (document.document_id === null) return t('Varias líneas')
  return document.is_order ? t('Pedido') : t('Anulación, devolución o descuento')
}

function More({ query, label }: {
  query: { hasNextPage: boolean, isFetchingNextPage: boolean, fetchNextPage: () => unknown }, label: string,
}) {
  if (!query.hasNextPage) return null
  return (
    <div>
      <button type="button" className="btn btn-secondary" disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}>
        {label}
      </button>
    </div>
  )
}
