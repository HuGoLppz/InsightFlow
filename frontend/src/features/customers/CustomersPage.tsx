/**
 * Tarea 5.5: pantalla «Clientes» (InsightFlow.md §7.5, D32).
 *
 * En cada moneda, de arriba abajo: la cobertura de los identificadores (D29),
 * los nuevos y recurrentes (D37), la segunda compra (D100), cuántos vuelven (D77), los segmentos de K-Means
 * frente a todos los clientes (D31), el reparto de las puntuaciones RFM (D28), la distribución de valor y
 * actividad (D50 y D51), los que se están perdiendo (D76) y la lista de clientes con su
 * segmento, por ventas netas (D52). Todas las cifras y los textos de las limitaciones llegan de la API: aquí solo se da formato.
 */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import type {
  Company, CurrencyNewReturning, CurrencyRfm, CustomerGroup, CustomerOrder, ScoreGroup, SegmentGroup, SegmentOverall, Segments,
} from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import {
  asSentence, formatAmount, formatDate, formatDateRange, formatInteger, formatPercent, formatQuantity, formatScore,
} from '../../format'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, type Granularity, periodFromAddress } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { ContactDownload } from './ContactDownload'
import { customerPath } from './customerLink'
import { CustomerSpendSection } from './CustomerSpendSection'
import { DistributionSection } from './DistributionSection'
import { LapsingSection } from './LapsingSection'
import { RetentionSection } from './RetentionSection'
import { SecondPurchaseSection } from './SecondPurchaseSection'
import '../panel/Panel.css'
import './Customers.css'

const PAGE_SIZE = 50

const NewReturningChart = lazy(() => import('./NewReturningChart').then((m) => ({ default: m.NewReturningChart })))

const GRANULARITIES: { id: Granularity, label: string }[] = [
  { id: 'day', label: 'Día' },
  { id: 'week', label: 'Semana' },
  { id: 'month', label: 'Mes' },
]

// D52. El título de la tabla dice en qué orden está.
const ORDERS: SortOption<CustomerOrder>[] = [
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'orders', label: 'Pedidos', noun: 'pedidos', type: 'number' },
  { id: 'last_purchase', label: 'Última compra', noun: 'última compra', type: 'date' },
  { id: 'customer', label: 'Identificador', noun: 'identificador', type: 'text' },
  { id: 'recency', label: 'Días', noun: 'días sin comprar', type: 'number', first: 'asc' },
  { id: 'r', label: 'R (recencia)', noun: 'puntuación de recencia', type: 'number' },
  { id: 'f', label: 'F (frecuencia)', noun: 'puntuación de frecuencia', type: 'number' },
  { id: 'm', label: 'M (valor)', noun: 'puntuación de valor', type: 'number' },
  { id: 'segment', label: 'Segmento', noun: 'número de segmento', type: 'number', first: 'asc' },
]

// Las exportaciones conservan sus órdenes de siempre (T55).
const EXPORT_ORDERS = ['net_sales', 'orders', 'last_purchase', 'customer'] as const

export function CustomersPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>Clientes</h1>
        <p className="muted">
          RFM y segmentos de los clientes identificados de {company.name}, con sus ventas confirmadas.
        </p>
      </header>
      {coverage.isPending && <p className="muted">Cargando…</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <CustomersBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        : <NoSales company={company} />)}
    </>
  )
}

function CustomersBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [params] = useSearchParams()
  // D28: el RFM abre con los 12 meses que terminan en la última venta; al volver de una
  // ficha, con el periodo que había.
  const periodState = usePeriod({ first, last }, periodFromAddress(params) ?? 'last12m')
  const [place, setPlace] = usePlace()
  const period: Scope = { ...periodState.period, ...place }
  const rfm = useQuery({
    queryKey: ['rfm', company.id, period],
    queryFn: () => api.getRfm(company.id, period),
    placeholderData: keepPreviousData,
  })
  // D37: nuevos y recurrentes, con el mismo periodo.
  const newReturning = useQuery({
    queryKey: ['new-customers', company.id, period],
    queryFn: () => api.getNewReturning(company.id, period),
    placeholderData: keepPreviousData,
  })
  const blocks = rfm.data?.by_currency ?? []

  return (
    <div className="stack panel">
      <FilterBar state={periodState} saved={<SavedViews company={company} screen="customers" period={periodState} />}>
        <PlaceFilter company={company} period={period} value={place} onChange={setPlace} />
      </FilterBar>
      <ErrorMessage error={rfm.error} />
      <ErrorMessage error={newReturning.error} />
      {rfm.data && (
        <div className="stack customers" aria-busy={rfm.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(rfm.data.date_from, rfm.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={place} />
            <span className="muted"> · La recencia se cuenta hasta el {formatDate(rfm.data.date_to)}.</span>
          </p>
          {Object.values(place).some(Boolean) && (
            <div className="notice">
              Todo se calcula solo con las compras que cumplen el filtro: un cliente que también compra
              fuera puede tener aquí otras puntuaciones y otro segmento.
            </div>
          )}
          {blocks.length === 0 && <div className="notice">{noSalesMessage(place)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              Hay ventas en {blocks.length} monedas. Cada una tiene su propio RFM y sus propios
              segmentos: los importes de monedas distintas no se convierten ni se suman.
            </div>
          )}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} block={block}
                           tenure={newReturning.data?.by_currency.find((b) => b.currency === block.currency)} />
          ))}
        </div>
      )}
    </div>
  )
}

function CurrencyBlock({ company, period, block, tenure }: {
  company: Company, period: Scope, block: CurrencyRfm, tenure: CurrencyNewReturning | undefined,
}) {
  const api = useApi()
  const headingId = `customers-${block.currency}`
  const segments = useQuery({
    queryKey: ['segments', company.id, block.currency, period],
    queryFn: () => api.getSegments(company.id, period, block.currency),
    enabled: block.available,
    placeholderData: keepPreviousData,
  })

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId}>Clientes en {block.currency}</h2>
      <SectionIndex currency={block.currency} tenure={tenure !== undefined} rfm={block.available} />
      <Coverage block={block} />
      {tenure && <NewReturningSection company={company} period={period} data={tenure} />}
      <SecondPurchaseSection company={company} period={period} currency={block.currency} />
      <RetentionSection company={company} period={period} currency={block.currency} />
      <CustomerSpendSection company={company} period={period} currency={block.currency} />
      {block.available && (
        <>
          <ErrorMessage error={segments.error} />
          {segments.isPending && <p className="muted">Calculando los segmentos…</p>}
          {segments.data && <SegmentsView data={segments.data} currency={block.currency} />}
          <ScoreTable block={block} />
          <DistributionSection company={company} period={period} currency={block.currency} />
        </>
      )}
      {/* No depende del RFM: también está cuando no se puede calcular. */}
      <LapsingSection company={company} period={period} currency={block.currency} />
      {block.available && (
        <CustomerList company={company} period={period} currency={block.currency}
                      segments={segments.data?.available ? segments.data.k ?? 0 : 0} />
      )}
    </section>
  )
}

/** T51: la página es larga; de aquí se salta a cada apartado. Solo salen los que hay. */
function SectionIndex({ currency, tenure, rfm }: { currency: string, tenure: boolean, rfm: boolean }) {
  const sections = [
    { id: 'new-returning', label: 'Nuevos y recurrentes', shown: tenure },
    { id: 'second', label: 'Segunda compra', shown: true },
    { id: 'retention', label: 'Cuántos vuelven', shown: true },
    { id: 'spend', label: 'Cuánto gastan', shown: true },
    { id: 'segments', label: 'Segmentos', shown: rfm },
    { id: 'distribution', label: 'Distribución', shown: rfm },
    { id: 'lapsing', label: 'Se están perdiendo', shown: true },
    { id: 'customer-list', label: 'Lista', shown: rfm },
  ]
  return (
    <nav className="section-index" aria-label={`Apartados de clientes en ${currency}`}>
      {sections.filter((s) => s.shown).map(({ id, label }) => (
        <a key={id} href={`#${id}-${currency}`}>{label}</a>
      ))}
    </nav>
  )
}

/** D37: clientes nuevos frente a recurrentes en el periodo, y su evolución. */
function NewReturningSection({ company, period, data }: {
  company: Company, period: Scope, data: CurrencyNewReturning,
}) {
  const api = useApi()
  const id = `new-returning-${data.currency}`
  const [chosen, setChosen] = useState<Granularity | null>(null)
  const granularity = chosen ?? autoGranularity(period)
  const evolution = useQuery({
    queryKey: ['new-customers-evolution', company.id, data.currency, period, granularity],
    queryFn: () => api.getNewReturningEvolution(company.id, period, data.currency, granularity),
    placeholderData: keepPreviousData,
  })

  return (
    <section aria-labelledby={id} className="card stack-sm">
      <div className="chart-head">
        <div className="section-head">
          <h3 id={id}>Clientes nuevos y recurrentes</h3>
          <p className="muted small">
            Nuevo: su primera compra en {data.currency}{period.country && ' en este lugar'} es de este periodo. Recurrente: ya había
            comprado{period.country && ' aquí'} antes. Hay ventas confirmadas en {data.currency} desde el {formatDate(data.history_from)}.
          </p>
        </div>
        <div className="segmented" role="group" aria-label="Agrupar por">
          {GRANULARITIES.map(({ id: g, label }) => (
            <button key={g} type="button" className="segmented-item" aria-pressed={granularity === g}
                    onClick={() => setChosen(g)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      {data.short_history && (
        <div className="notice notice-warn">
          {data.history_days === 0
            ? <>Los datos empiezan el {formatDate(data.history_from)}, dentro del periodo: no se ven
                compras anteriores, así que todos los clientes cuentan como nuevos.</>
            : <>Antes del periodo solo hay {formatInteger(data.history_days)}{' '}
                {data.history_days === 1 ? 'día' : 'días'} de historia: muchos clientes recurrentes
                pueden contar como nuevos, porque no se ven sus compras anteriores.</>}
        </div>
      )}
      <div className="tenure-grid">
        <TenureGroup name="Nuevos" group={data.new} currency={data.currency} />
        <TenureGroup name="Recurrentes" group={data.returning} currency={data.currency} />
      </div>
      <ErrorMessage error={evolution.error} />
      {evolution.data && (
        <Suspense fallback={<div className="chart-placeholder muted">Cargando el gráfico…</div>}>
          <NewReturningChart evolution={evolution.data} period={period} />
        </Suspense>
      )}
    </section>
  )
}

function TenureGroup({ name, group, currency }: { name: string, group: CustomerGroup, currency: string }) {
  return (
    <div role="group" aria-label={name} className="tenure">
      <span className="segment-name">{name}</span>
      <p className="segment-size">
        <strong className="num">{formatInteger(group.customers)}</strong>
        <span className="muted"> clientes{group.share_pct !== null && ` · ${formatPercent(group.share_pct)}`}</span>
      </p>
      <p className="small">
        {formatAmount(group.net_sales, currency)} de ventas netas
        {group.net_sales_share_pct !== null && (
          <span className="muted"> · {formatPercent(group.net_sales_share_pct)} del total</span>
        )}
      </p>
    </div>
  )
}

function Coverage({ block }: { block: CurrencyRfm }) {
  const id = `coverage-${block.currency}`
  return (
    <section aria-labelledby={id} className="card customers-coverage">
      <h3 id={id} className="card-title">Cobertura de los identificadores de cliente</h3>
      {block.net_sales_with_customer_pct !== null && (
        <p className="coverage-figure">
          <strong className="num">{formatPercent(block.net_sales_with_customer_pct)}</strong>
          <span> de las ventas netas tiene cliente identificado</span>
        </p>
      )}
      <p className="muted small">
        {formatPercent(block.lines_with_customer_pct)} de las líneas.
        Sin cliente: {formatInteger(block.lines_without_customer)} líneas
        y {formatAmount(block.net_sales_without_customer, block.currency)} de ventas netas.
        {' '}Quedan fuera {formatInteger(block.excluded_without_sale)} clientes sin ninguna venta
        y {formatInteger(block.excluded_without_positive_value)} con ventas netas 0 o negativas.
      </p>
      {/* D43: una cobertura por encima del 100 % es correcta; la nota explica por qué. */}
      {block.coverage_note && <p className="notice">{asSentence(block.coverage_note)}.</p>}
      {block.coverage_warning && <div className="notice notice-warn">Aviso: {block.coverage_warning}.</div>}
      {!block.available && (
        <div className="notice notice-warn">
          El RFM y los segmentos no están disponibles: {block.reason}.
        </div>
      )}
    </section>
  )
}

function SegmentsView({ data, currency }: { data: Segments, currency: string }) {
  const id = `segments-${currency}`
  const limitsId = `limits-${currency}`
  if (!data.available || !data.overall) {
    return (
      <section aria-labelledby={id} className="stack-sm">
        <h3 id={id}>Segmentos</h3>
        <div className="notice">No hay segmentos: {data.reason}.</div>
      </section>
    )
  }
  return (
    <>
      <section aria-labelledby={id} className="stack-sm">
        <div className="section-head">
          <h3 id={id}>Segmentos</h3>
          <p className="muted small">
            {formatInteger(data.customers ?? 0)} clientes en {data.k} grupos de K-Means, numerados
            de menor a mayor valor. Silueta {formatScore(data.silhouette ?? 0)} · estabilidad{' '}
            {formatScore(data.stability ?? 0)}. Medianas del grupo; entre paréntesis, las de todos.
          </p>
        </div>
        <div className="segment-grid">
          {data.groups.map((group) => (
            <SegmentCard key={group.number} group={group} overall={data.overall!} currency={currency} />
          ))}
        </div>
      </section>
      <section aria-labelledby={limitsId} className="card limitations">
        <h3 id={limitsId} className="card-title">Cómo leer los segmentos</h3>
        <dl>
          {data.limitations.map((item) => (
            <div key={item.title} className="limitation">
              <dt>{item.title}</dt>
              <dd>{item.text}</dd>
            </div>
          ))}
        </dl>
      </section>
    </>
  )
}

function SegmentCard({ group, overall, currency }: { group: SegmentGroup, overall: SegmentOverall, currency: string }) {
  const name = `Segmento ${group.number}`
  return (
    <div role="group" aria-label={name} className="card segment">
      <div className="segment-head">
        <span className="segment-name">{name}</span>
        <span className="muted small">Silueta {group.silhouette === null ? '—' : formatScore(group.silhouette)}</span>
      </div>
      <p className="segment-size">
        <strong className="num">{formatInteger(group.customers)}</strong>
        <span className="muted"> clientes · {formatPercent(group.share)}</span>
      </p>
      <div className="segment-share">
        <div className="share-track" aria-hidden="true">
          <div className="share-fill" style={{ width: `${Math.min(100, Number(group.net_sales_share))}%` }} />
        </div>
        <span className="small"><strong>{formatPercent(group.net_sales_share)}</strong> de las ventas netas</span>
      </div>
      <dl className="segment-measures">
        <div>
          <dt>Última compra</dt>
          <dd>hace {days(group.recency.median)} <span className="muted">({days(overall.recency.median)})</span></dd>
        </div>
        <div>
          <dt>Pedidos</dt>
          <dd>{formatQuantity(group.frequency.median)} <span className="muted">({formatQuantity(overall.frequency.median)})</span></dd>
        </div>
        <div>
          <dt>Ventas netas por cliente</dt>
          <dd>
            {formatAmount(group.monetary.median, currency)}{' '}
            <span className="muted">({formatAmount(overall.monetary.median, currency)})</span>
          </dd>
        </div>
      </dl>
    </div>
  )
}

function days(value: string): string {
  return `${formatQuantity(value)} ${Number(value) === 1 ? 'día' : 'días'}`
}

/** «12 – 30 días»; si el rango es un solo valor, «3 pedidos» o «1 pedido». */
function range(group: ScoreGroup, one: string, many: string): string {
  const [min, max] = [String(group.min), String(group.max)]
  if (min === max) return `${formatQuantity(min)} ${Number(min) === 1 ? one : many}`
  return `${formatQuantity(min)} – ${formatQuantity(max)} ${many}`
}

function ScoreTable({ block }: { block: CurrencyRfm }) {
  const byScore = (groups: ScoreGroup[], score: number) => groups.find((g) => g.score === score)
  // Una puntuación sin clientes no tiene rango: la API da min y max vacíos.
  const cell = (group: ScoreGroup | undefined, range: (g: ScoreGroup) => string) => {
    if (!group) return '—'
    if (group.min === null || group.max === null) return formatInteger(group.customers)
    return <>{formatInteger(group.customers)} <span className="muted small">· {range(group)}</span></>
  }
  return (
    <div className="table-wrap">
      <table className="table table-records">
        <caption>Puntuaciones R, F y M: clientes en cada una y su rango (5 es lo mejor)</caption>
        <thead>
          <tr>
            <th scope="col">Puntuación</th>
            <th scope="col">Recencia (última compra)</th>
            <th scope="col">Frecuencia (pedidos)</th>
            <th scope="col">Valor (ventas netas)</th>
          </tr>
        </thead>
        <tbody>
          {[5, 4, 3, 2, 1].map((score) => (
            <tr key={score}>
              <th scope="row" className="cell-title" data-label="Puntuación">{score}</th>
              <td data-label="Recencia">{cell(byScore(block.recency, score), (g) => range(g, 'día', 'días'))}</td>
              <td data-label="Frecuencia">{cell(byScore(block.frequency, score), (g) => range(g, 'pedido', 'pedidos'))}</td>
              <td data-label="Valor">
                {cell(byScore(block.monetary, score),
                      (g) => `${formatAmount(String(g.min))} – ${formatAmount(String(g.max))} ${block.currency}`)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CustomerList({ company, period, currency, segments }: {
  company: Company, period: Scope, currency: string, segments: number,
}) {
  const api = useApi()
  const [chosenSegment, setSegment] = useState<number | null>(null)
  // Donde no hay segmentos no se ve el desplegable: el elegido antes no puede seguir filtrando.
  const segment = chosenSegment !== null && chosenSegment <= segments ? chosenSegment : null
  const sort = useSort('orden', ORDERS, 'net_sales')
  const { order, direction } = sort
  const id = `customer-list-${currency}`
  const filterId = `segment-filter-${currency}`
  const customers = useInfiniteQuery({
    queryKey: ['segment-customers', company.id, currency, period, segment, order, direction],
    queryFn: ({ pageParam }) => api.listSegmentCustomers(company.id, period, currency, {
      segment: segment ?? undefined, order, direction, cursor: pageParam, limit: PAGE_SIZE,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = customers.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <section aria-labelledby={id} className="stack-sm">
      <h3 id={id}>Lista de clientes</h3>
      <div className="customers-controls">
        {segments > 0 && (
          <div className="field customers-filter">
            <label htmlFor={filterId}>Segmento</label>
            <select id={filterId} className="select" value={segment ?? ''}
                    onChange={(e) => setSegment(e.target.value ? Number(e.target.value) : null)}>
              <option value="">Todos</option>
              {Array.from({ length: segments }, (_, i) => i + 1).map((n) => (
                <option key={n} value={n}>Segmento {n}</option>
              ))}
            </select>
          </div>
        )}
      </div>
      {items.length > 0 && (
        <ExportButtons company={company} table="segments/customers" what={`clientes en ${currency}`}
                       scope={period} currency={currency} query={{ order: EXPORT_ORDERS.find((id) => id === order), segment: segment ?? undefined }} />
      )}
      {items.length > 0 && (
        <ContactDownload company={company} list={{ kind: 'segment', scope: period, currency, segment: segment ?? undefined }}
                         title={segment === null ? 'Correos de los clientes de la lista, para Mailchimp o Klaviyo'
                           : `Correos del segmento ${segment}, para Mailchimp o Klaviyo`} />
      )}
      <ErrorMessage error={customers.error} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={`clientes en ${currency}`} />
        <table className="table table-records records-wide" aria-busy={customers.isFetching}>
          <caption>Clientes en {currency}, {sort.caption}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="customer">Cliente</SortHeader>
              <SortHeader sort={sort} id="last_purchase">Última compra</SortHeader>
              <SortHeader sort={sort} id="recency" className="num">Días</SortHeader>
              <SortHeader sort={sort} id="orders" className="num">Pedidos</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">Ventas netas</SortHeader>
              <SortHeader sort={sort} id="r" className="num"><abbr title="Recencia">R</abbr></SortHeader>
              <SortHeader sort={sort} id="f" className="num"><abbr title="Frecuencia">F</abbr></SortHeader>
              <SortHeader sort={sort} id="m" className="num"><abbr title="Valor">M</abbr></SortHeader>
              <SortHeader sort={sort} id="segment" className="num">Segmento</SortHeader>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.customer_ref}>
                <td className="cell-title"><Link to={customerPath(company, c.customer_ref, currency, period)}>{c.customer_ref}</Link></td>
                <td className="nowrap" data-label="Última compra">{formatDate(c.last_purchase)}</td>
                <td className="num" data-label="Días">{formatInteger(c.recency_days)}</td>
                <td className="num" data-label="Pedidos">{formatInteger(c.frequency)}</td>
                <td className="num cell-main" data-unit={currency}>{formatAmount(c.monetary)}</td>
                <td className="num" data-label="R">{c.r_score}</td>
                <td className="num" data-label="F">{c.f_score}</td>
                <td className="num" data-label="M">{c.m_score}</td>
                <td className="num" data-label="Segmento">{c.segment ?? '—'}</td>
              </tr>
            ))}
            {customers.isSuccess && items.length === 0 && (
              <tr><td colSpan={9} className="muted">No hay clientes que mostrar.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {customers.isPending && <p className="muted">Cargando clientes…</p>}
      {customers.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={customers.isFetchingNextPage}
                  onClick={() => void customers.fetchNextPage()}>
            Ver más clientes
          </button>
        </div>
      )}
    </section>
  )
}
