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
import type { Company, CustomerDetail } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatInteger, formatQuantity } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { usePlace, type Scope } from '../geography/usePlace'
import { KpiTile, type KpiKind } from '../panel/KpiTile'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, presetPeriod, type Granularity } from '../panel/period'
import { PeriodBar } from '../panel/PeriodBar'
import { usePeriod } from '../panel/usePeriod'
import { customersPath, periodInAddress } from './customerLink'
import '../batches/Batches.css'
import '../panel/Panel.css'
import '../geography/Analysis.css'
import './Customers.css'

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
        <header className="page-header"><h1>Ficha de cliente</h1></header>
        <p className="notice">
          Falta el cliente. Elígelo en la lista de <Link to={`/empresas/${company.id}/clientes`}>Clientes</Link>.
        </p>
      </>
    )
  }
  return (
    <>
      {coverage.isPending && <p className="muted">Cargando…</p>}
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
        <Link to={customersPath(company, listScope)} className="back-link">← Clientes</Link>
        <h1 className="customer-title">Cliente {customer}</h1>
        <p className="muted">Sus ventas confirmadas en {company.name}.</p>
      </header>
      <div className="stack panel">
        <PeriodBar state={periodState} />
        <div className="card analysis-controls">
          <PlaceFilter company={company} period={period} value={place} onChange={setPlace} />
          {data && data.currencies.length > 1 && (
            <div className="field">
              <span className="field-label" id="currency-label">Moneda</span>
              <div className="segmented" role="group" aria-labelledby="currency-label">
                {data.currencies.map((code) => (
                  <button key={code} type="button" className="segmented-item" aria-pressed={code === currency}
                          onClick={() => setCurrency(code)}>
                    {code}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
        <ErrorMessage error={detail.error} />
        {!data && detail.isPending && <p className="muted">Cargando la ficha…</p>}
        {data && !detail.isError && (
          <div className="stack panel-summary" aria-busy={detail.isFetching}>
            <p className="period-summary">
              <strong>{formatDate(data.date_from)} – {formatDate(data.date_to)}</strong>
              <PlaceSummary company={company} period={period} place={place} />
            </p>
            <div className="kpi-grid">
              {KINDS.map((kind) => (
                <KpiTile key={kind} kind={kind} currency={data.currency} current={data.indicators[kind]}
                         definition={data.definitions[kind]} />
              ))}
            </div>
            <Purchases detail={data} />
            <SegmentCard company={company} customer={customer} currency={currency} scope={listScope} />
            <Suspense fallback={<div className="card chart-placeholder muted">Cargando el gráfico…</div>}>
              <EvolutionChart
                currency={data.currency} series={data} period={{ from: data.date_from, to: data.date_to }}
                granularity={data.granularity as Granularity} onGranularity={setChosenGranularity}
                definition={undefined} loading={detail.isFetching} error={null} />
            </Suspense>
            <ProductTable company={company} customer={customer} currency={currency} period={period} />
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
    return <div className="notice">No hizo ninguna compra en {detail.currency} en este periodo.</div>
  }
  return (
    <p>
      Última compra: <strong>{formatDate(detail.last_purchase)}</strong>
      {' '}({formatInteger(detail.recency_days)} {detail.recency_days === 1 ? 'día' : 'días'} antes del
      final del periodo). Primera del periodo: {formatDate(detail.first_purchase)}.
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
      <h2 id="customer-segment-title">{row?.segment ? `Segmento ${row.segment}` : 'Segmento'}</h2>
      <ErrorMessage error={segment.error} />
      {segment.isPending && <p className="muted">Calculando el segmento…</p>}
      {row && (
        <p>
          Puntuaciones de 1 a 5: recencia <strong>{row.r_score}</strong>, frecuencia{' '}
          <strong>{row.f_score}</strong> y valor <strong>{row.m_score}</strong>.
        </p>
      )}
      {segment.data?.reason && <p>{row ? 'Sin segmento' : 'Sin puntuaciones ni segmento'}: {segment.data.reason}.</p>}
      <p className="muted small">
        Es el del periodo elegido en «Clientes», del {formatDate(scope.from)} al {formatDate(scope.to)}
        <PlaceSummary company={company} period={scope} place={scope} />. No cambia con el periodo de esta ficha.
      </p>
    </section>
  )
}

type TableProps = { company: Company, customer: string, currency: string, period: Scope }

function ProductTable({ company, customer, currency, period }: TableProps) {
  const api = useApi()
  const products = useInfiniteQuery({
    queryKey: ['customer-products', company.id, customer, currency, period],
    queryFn: ({ pageParam }) => api.listCustomerProducts(company.id, period, currency, customer,
                                                         { cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const items = products.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <div className="stack-sm">
      <ErrorMessage error={products.error} />
      <div className="table-wrap">
        <table className="table" aria-busy={products.isFetching}>
          <caption>Productos que ha comprado, de más a menos ventas netas</caption>
          <thead>
            <tr>
              <th scope="col">Producto</th>
              <th scope="col" className="num">Unidades</th>
              <th scope="col" className="num">Ventas netas ({currency})</th>
            </tr>
          </thead>
          <tbody>
            {items.map((p) => (
              <tr key={p.product_ref}>
                <td className="product-name">{p.product_name ?? p.product_ref}<small>{p.product_ref}</small></td>
                <td className="num">{p.units === null ? '—' : formatQuantity(p.units)}</td>
                <td className="num">{formatAmount(p.net_sales)}</td>
              </tr>
            ))}
            {products.isSuccess && items.length === 0 && (
              <tr><td colSpan={3} className="muted">No hay productos en este periodo.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <More query={products} label="Ver más productos" />
    </div>
  )
}

function DocumentTable({ company, customer, currency, period }: TableProps) {
  const api = useApi()
  const documents = useInfiniteQuery({
    queryKey: ['customer-documents', company.id, customer, currency, period],
    queryFn: ({ pageParam }) => api.listCustomerDocuments(company.id, period, currency, customer,
                                                          { cursor: pageParam, limit: PAGE_SIZE }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  })
  const items = documents.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <div className="stack-sm">
      <ErrorMessage error={documents.error} />
      <div className="table-wrap">
        <table className="table" aria-busy={documents.isFetching}>
          <caption>Pedidos y devoluciones, del más reciente al más antiguo</caption>
          <thead>
            <tr>
              <th scope="col">Documento</th>
              <th scope="col">Fecha</th>
              <th scope="col">Tipo</th>
              <th scope="col" className="num">Líneas</th>
              <th scope="col" className="num">Unidades</th>
              <th scope="col" className="num">Ventas netas ({currency})</th>
            </tr>
          </thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.document_id === null ? 'none' : `id:${d.document_id}`}>
                <td>{d.document_id ?? 'Sin número de documento'}</td>
                <td className="nowrap">{d.day ? formatDate(d.day) : 'Varias'}</td>
                <td>{kindOf(d)}</td>
                <td className="num">{formatInteger(d.lines)}</td>
                <td className="num">{d.units === null ? '—' : formatQuantity(d.units)}</td>
                <td className="num">{formatAmount(d.net_sales)}</td>
              </tr>
            ))}
            {documents.isSuccess && items.length === 0 && (
              <tr><td colSpan={6} className="muted">No hay documentos en este periodo.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <More query={documents} label="Ver más documentos" />
    </div>
  )
}

function kindOf(document: { document_id: string | null, is_order: boolean }): string {
  if (document.document_id === null) return 'Varias líneas'
  return document.is_order ? 'Pedido' : 'Anulación, devolución o descuento'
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
