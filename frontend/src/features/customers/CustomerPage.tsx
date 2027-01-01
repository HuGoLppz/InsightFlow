/**
 * La ficha de un cliente (IMPROVEMENTS.md, mejora 2; D73), en una moneda. Empieza por la persona
 * (D132): cada cuánto compra y si lo que lleva sin venir es normal. Después, sus pedidos, lo que
 * suele llevarse y lo que ha dejado de pedir.
 *
 * Se abre con toda su historia, y se puede acotar con los filtros, que están plegados. El grupo es
 * siempre el del periodo de «Clientes», que va en la dirección. Todas las cifras llegan de la API.
 */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import type { Company, CustomerDetail , DocumentOrder, ProductOrder } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { asSentence, currencySign, formatAmount, formatDate, formatDateRange, formatInteger, formatQuantity } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { PlaceSummary } from '../geography/PlaceFilter'
import { usePlace, type Scope } from '../geography/usePlace'
import { DroppedProductsSection } from './DroppedProductsSection'
import { MergedCodes } from '../merges/MergedCodes'
import { PLACE_PARAMS } from '../filters/keys'
import { KPI_LABELS } from '../panel/kpiLabels'
import type { KpiKind } from '../panel/KpiTile'
import type { Figure } from '../products/figures'
import { Figures } from '../products/PickedLayout'
import { useProductLink } from '../products/productLink'
import { FilterBar } from '../panel/FilterBar'
import { NoSales } from '../panel/NoSales'
import { type Granularity } from '../panel/period'
import { useGranularity, useOwnPeriod, usePeriod } from '../panel/usePeriod'
import { canManageCompany } from '../../permissions'
import { customersPath } from './customerLink'
import { useCustomerNames } from './CustomerNames'
import { EraseCustomer } from './EraseCustomer'
import { RhythmSection } from './RhythmSection'
import '../batches/Batches.css'
import '../panel/Panel.css'
import '../geography/Analysis.css'
import './Customers.css'
import { t, options, tx } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

const PAGE_SIZE = 10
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
        <PageHeader title={t('Ficha de cliente')} />
        <p className="notice">
          {tx('Falta el cliente. Elígelo en la lista de <a>Clientes</a>.',
              { a: (text) => <Link to={`/empresas/${company.id}/clientes`}>{text}</Link> })}
        </p>
      </>
    )
  }
  return (
    <>
      {coverage.isPending && <><PageHeader title={t('Cliente {ref}', { ref: customer })} /><Loading shape="page" /></>}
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
  const periodState = useOwnPeriod({ first, last }, 'all')
  const [granularity, chooseGranularity] = useGranularity(periodState.period)
  const period: Scope = { ...periodState.period, ...place }
  // Sin periodo en la dirección, el de «Clientes» al abrirla (D125).
  const listScope: Scope = { ...usePeriod({ first, last }).period, ...place }
  const filtered = PLACE_PARAMS.some((name) => params.has(name))
  const detail = useQuery({
    queryKey: ['customer', company.id, customer, currency, period, granularity],
    queryFn: () => api.getCustomer(company.id, period, currency, customer, granularity),
    placeholderData: keepPreviousData,
  })
  const data = detail.data
  // Con el código de un cliente unido a otro (D118), la ficha es la del principal.
  const shown = data && !detail.isPlaceholderData ? data.customer_ref : customer
  const fullName = useCustomerNames(company, [shown])[shown]

  function setCurrency(value: string) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set('moneda', value)
      return next
    })
  }

  return (
    <>
      <PageHeader title={t('Cliente {ref}', { ref: shown })} className="customer-title"
                  back={<Link to={customersPath(company, params)} className="back-link">← {t('Clientes')}</Link>}>
        {fullName && fullName.toLowerCase() !== shown.toLowerCase() && <p className="customer-full-name">{fullName}</p>}
        <p>{t('Sus ventas confirmadas en {name}.', { name: company.name })}</p>
        <MergedCodes company={company} kind="customer" code={customer} />
      </PageHeader>
      <div className="stack panel customer-page">
        <RhythmSection company={company} customer={customer} currency={currency} period={period}>
          <GroupLine company={company} customer={customer} currency={currency} scope={listScope} />
        </RhythmSection>
        <CustomerFilters open={filtered} period={period} company={company}>
          <FilterBar company={company} state={periodState} place={[place, setPlace]} />
        </CustomerFilters>
        {data && data.currencies.length > 1 && (
          <SegmentedField label={t('Moneda')} options={data.currencies.map((code) => ({ id: code, label: code }))}
                          value={currency} onChange={setCurrency} />
        )}
        <ErrorMessage error={detail.error} />
        {!data && detail.isPending && <Loading shape="page" text={t('Cargando la ficha…')} />}
        {data && !detail.isError && (
          <div className="customer-parts" aria-busy={detail.isFetching}>
            <section aria-label={t('Sus cifras')}>
              <Figures figures={KINDS.map((kind) => figure(kind, data))} />
              {!data.last_purchase && (
                <div className="notice">{t('No hizo ninguna compra en {currency} en este periodo.', { currency: data.currency })}</div>
              )}
            </section>
            <DocumentTable company={company} customer={customer} currency={currency} period={period} />
            <ProductTable company={company} customer={customer} currency={currency} period={period} />
            <DroppedProductsSection company={company} customer={shown} currency={currency} period={period} />
            <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
              <EvolutionChart
                currency={data.currency} series={data} period={{ from: data.date_from, to: data.date_to }}
                granularity={data.granularity as Granularity} onGranularity={chooseGranularity}
                definition={undefined} loading={detail.isFetching} error={null} />
            </Suspense>
            {canManageCompany(company) && !company.is_example && <EraseCustomer company={company} customer={shown} />}
            <Definitions definitions={data.definitions} />
          </div>
        )}
      </div>
    </>
  )
}

/** Los filtros, plegados: la ficha es de toda su historia mientras nadie diga otra cosa. */
function CustomerFilters({ company, period, open, children }: {
  company: Company, period: Scope, open: boolean, children: ReactNode,
}) {
  const [opened, setOpened] = useState(open)
  return (
    <details className="customer-filters" open={opened} onToggle={(e) => setOpened(e.currentTarget.open)}>
      <summary>
        <strong>{formatDateRange(period.from, period.to)}</strong>
        <PlaceSummary company={company} period={period} place={period} />
        <span className="customer-filters-change">{t('Cambiar')}</span>
      </summary>
      {children}
    </details>
  )
}

function figure(kind: KpiKind, data: CustomerDetail): Figure {
  const { value, available, reason } = data.indicators[kind]
  const text = value === null || !available ? '—' : kind === 'orders' ? formatInteger(Number(value))
    : kind === 'units' ? formatQuantity(String(value)) : formatAmount(String(value), data.currency)
  return { label: KPI_LABELS[kind], value: text, note: available ? undefined : asSentence(reason ?? '') }
}

/** Su grupo en el periodo de «Clientes», no en el de la ficha. */
function GroupLine({ company, customer, currency, scope }: {
  company: Company, customer: string, currency: string, scope: Scope,
}) {
  const api = useApi()
  const segment = useQuery({
    queryKey: ['customer-segment', company.id, customer, currency, scope],
    queryFn: () => api.getCustomerSegment(company.id, scope, currency, customer),
  })
  const row = segment.data?.customer

  return (
    <div className="customer-group">
      <ErrorMessage error={segment.error} />
      {segment.isPending && <Loading text={t('Calculando el grupo…')} />}
      {segment.data?.group && (
        <p>{tx('Está en el grupo <b>«{name}»</b>.', { name: segment.data.group, b: (text) => <strong>{text}</strong> })}</p>
      )}
      {segment.data?.reason && <p>{t('Sin grupo: {reason}.', { reason: segment.data.reason })}</p>}
      {segment.data && (
        <details className="kpi-definition">
          <summary>{t('¿De qué grupo se habla?')}</summary>
          <p>
            {t('Es el del periodo elegido en «Clientes», del {from} al {to}', { from: formatDate(scope.from), to: formatDate(scope.to) })}
            <PlaceSummary company={company} period={scope} place={scope} />. {t('No cambia con el periodo de esta ficha.')}
          </p>
          {row && (
            <p>
              {tx('Puntuaciones de 1 a 5: recencia <b>{r}</b>, frecuencia <b>{f}</b> y valor <b>{m}</b>.',
                  { r: row.r_score ?? '', f: row.f_score ?? '', m: row.m_score ?? '', b: (text) => <strong>{text}</strong> })}
            </p>
          )}
        </details>
      )}
    </div>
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
  const productLink = useProductLink(company)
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
    <section className="stack-sm" aria-labelledby="customer-products">
      <h2 id="customer-products">{t('Lo que suele llevarse')}</h2>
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
                <td className="product-name cell-title"><Link to={productLink(p.product_ref, p.product_name, currency)}>{p.product_name ?? p.product_ref}</Link><small>{p.product_ref}</small></td>
                <td className="num" data-label={t('Unidades')}>{p.units === null ? '—' : formatQuantity(p.units)}</td>
                <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(p.net_sales)}</td>
              </tr>
            ))}
            {products.isSuccess && items.length === 0 && (
              <tr><td colSpan={3} className="muted">{t('No hay productos en este periodo.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <More query={products} label={t('Ver más productos')} />
    </section>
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
    <section className="stack-sm" aria-labelledby="customer-documents">
      <h2 id="customer-documents">{t('Sus pedidos')}</h2>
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
                <td className="cell-title">
                  {d.document_id === null ? t('Sin número de documento')
                    : <Link to={`/empresas/${company.id}/ventas/pedido?${new URLSearchParams({ numero: d.document_id })}`}>{d.document_id}</Link>}
                </td>
                <td className="nowrap">{d.day ? formatDate(d.day) : t('Varias')}</td>
                <td>{kindOf(d)}</td>
                <td className="num" data-label={t('Líneas')}>{formatInteger(d.lines)}</td>
                <td className="num" data-label={t('Unidades')}>{d.units === null ? '—' : formatQuantity(d.units)}</td>
                <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(d.net_sales)}</td>
              </tr>
            ))}
            {documents.isSuccess && items.length === 0 && (
              <tr><td colSpan={6} className="muted">{t('No hay documentos en este periodo.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <More query={documents} label={t('Ver más documentos')} />
    </section>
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
