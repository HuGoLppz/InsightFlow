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
import { CompareField, ComparedCells, ComparedHeaders, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { useRowComparison } from '../compare/useRowComparison'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, type Granularity, periodFromAddress } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { ContactDownload } from './ContactDownload'
import { customerPath } from './customerLink'
import { CustomerSpendSection } from './CustomerSpendSection'
import { DistributionSection } from './DistributionSection'
import { DecliningSection } from './DecliningSection'
import { DroppedProductsSection } from './DroppedProductsSection'
import { LapsingSection } from './LapsingSection'
import { RetentionSection } from './RetentionSection'
import { SecondPurchaseSection } from './SecondPurchaseSection'
import '../panel/Panel.css'
import './Customers.css'
import { t, options, tn, tx } from '../../i18n'

const PAGE_SIZE = 50

const NewReturningChart = lazy(() => import('./NewReturningChart').then((m) => ({ default: m.NewReturningChart })))

const GRANULARITIES = options<{ id: Granularity, label: string }, 'label'>([
  { id: 'day', label: 'Día' },
  { id: 'week', label: 'Semana' },
  { id: 'month', label: 'Mes' },
], 'label')

// D52. El título de la tabla dice en qué orden está.
const ORDERS = options<SortOption<CustomerOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'orders', label: 'Pedidos', noun: 'pedidos', type: 'number' },
  { id: 'last_purchase', label: 'Última compra', noun: 'última compra', type: 'date' },
  { id: 'customer', label: 'Identificador', noun: 'identificador', type: 'text' },
  { id: 'recency', label: 'Días', noun: 'días sin comprar', type: 'number', first: 'asc' },
  { id: 'r', label: 'R (recencia)', noun: 'puntuación de recencia', type: 'number' },
  { id: 'f', label: 'F (frecuencia)', noun: 'puntuación de frecuencia', type: 'number' },
  { id: 'm', label: 'M (valor)', noun: 'puntuación de valor', type: 'number' },
  { id: 'segment', label: 'Segmento', noun: 'número de segmento', type: 'number', first: 'asc' },
], 'label', 'noun')

// Las exportaciones conservan sus órdenes de siempre (T55).
const EXPORT_ORDERS = ['net_sales', 'orders', 'last_purchase', 'customer', 'change'] as const

export function CustomersPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>{t('Clientes')}</h1>
        <p className="muted">
          {t('RFM y segmentos de los clientes identificados de {name}, con sus ventas confirmadas.', { name: company.name })}
        </p>
      </header>
      {coverage.isPending && <p className="muted">{t('Cargando…')}</p>}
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
        <CompareField period={periodState.period} />
      </FilterBar>
      <ErrorMessage error={rfm.error} />
      <ErrorMessage error={newReturning.error} />
      {rfm.data && (
        <div className="stack customers" aria-busy={rfm.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(rfm.data.date_from, rfm.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={place} />
            <span className="muted"> · {t('La recencia se cuenta hasta el {date}.', { date: formatDate(rfm.data.date_to) })}</span>
          </p>
          {Object.values(place).some(Boolean) && (
            <div className="notice">
              {t('Todo se calcula solo con las compras que cumplen el filtro: un cliente que también compra fuera puede tener aquí otras puntuaciones y otro segmento.')}
            </div>
          )}
          {blocks.length === 0 && <div className="notice">{noSalesMessage(place)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una tiene su propio RFM y sus propios segmentos: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una tiene su propio RFM y sus propios segmentos: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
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
      <h2 id={headingId}>{t('Clientes en {currency}', { currency: block.currency })}</h2>
      <SectionIndex currency={block.currency} tenure={tenure !== undefined} rfm={block.available} />
      <Coverage block={block} />
      {tenure && <NewReturningSection company={company} period={period} data={tenure} />}
      <SecondPurchaseSection company={company} period={period} currency={block.currency} />
      <RetentionSection company={company} period={period} currency={block.currency} />
      <CustomerSpendSection company={company} period={period} currency={block.currency} />
      {block.available && (
        <>
          <ErrorMessage error={segments.error} />
          {segments.isPending && <p className="muted">{t('Calculando los segmentos…')}</p>}
          {segments.data && <SegmentsView data={segments.data} currency={block.currency} />}
          <ScoreTable block={block} />
          <DistributionSection company={company} period={period} currency={block.currency} />
        </>
      )}
      {/* No depende del RFM: también está cuando no se puede calcular. */}
      <LapsingSection company={company} period={period} currency={block.currency} />
      <DecliningSection company={company} period={period} currency={block.currency} />
      <DroppedProductsSection company={company} period={period} currency={block.currency} />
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
    { id: 'new-returning', label: t('Nuevos y recurrentes'), shown: tenure },
    { id: 'second', label: t('Segunda compra'), shown: true },
    { id: 'retention', label: t('Cuántos vuelven'), shown: true },
    { id: 'spend', label: t('Cuánto gastan'), shown: true },
    { id: 'segments', label: t('Segmentos'), shown: rfm },
    { id: 'distribution', label: t('Distribución'), shown: rfm },
    { id: 'lapsing', label: t('Se están perdiendo'), shown: true },
    { id: 'customer-list', label: t('Lista'), shown: rfm },
  ]
  return (
    <nav className="section-index" aria-label={t('Apartados de clientes en {currency}', { currency })}>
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
          <h3 id={id}>{t('Clientes nuevos y recurrentes')}</h3>
          <p className="muted small">
            {period.country
              ? t('Nuevo: su primera compra en {currency} en este lugar es de este periodo. Recurrente: ya había comprado aquí antes.',
                  { currency: data.currency })
              : t('Nuevo: su primera compra en {currency} es de este periodo. Recurrente: ya había comprado antes.',
                  { currency: data.currency })}{' '}
            {t('Hay ventas confirmadas en {currency} desde el {date}.',
               { currency: data.currency, date: formatDate(data.history_from) })}
          </p>
        </div>
        <div className="segmented" role="group" aria-label={t('Agrupar por')}>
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
            ? t('Los datos empiezan el {date}, dentro del periodo: no se ven compras anteriores, así que todos los clientes cuentan como nuevos.',
                { date: formatDate(data.history_from) })
            : tn('Antes del periodo solo hay {n} día de historia: muchos clientes recurrentes pueden contar como nuevos, porque no se ven sus compras anteriores.',
                 'Antes del periodo solo hay {n} días de historia: muchos clientes recurrentes pueden contar como nuevos, porque no se ven sus compras anteriores.',
                 { n: data.history_days })}
        </div>
      )}
      <div className="tenure-grid">
        <TenureGroup name={t('Nuevos')} group={data.new} currency={data.currency} />
        <TenureGroup name={t('Recurrentes')} group={data.returning} currency={data.currency} />
      </div>
      <ErrorMessage error={evolution.error} />
      {evolution.data && (
        <Suspense fallback={<div className="chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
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
        <span className="muted"> {t('clientes')}{group.share_pct !== null && ` · ${formatPercent(group.share_pct)}`}</span>
      </p>
      <p className="small">
        {t('{amount} de ventas netas', { amount: formatAmount(group.net_sales, currency) })}
        {group.net_sales_share_pct !== null && (
          <span className="muted"> · {t('{percent} del total', { percent: formatPercent(group.net_sales_share_pct) })}</span>
        )}
      </p>
    </div>
  )
}

function Coverage({ block }: { block: CurrencyRfm }) {
  const id = `coverage-${block.currency}`
  return (
    <section aria-labelledby={id} className="card customers-coverage">
      <h3 id={id} className="card-title">{t('Cobertura de los identificadores de cliente')}</h3>
      {block.net_sales_with_customer_pct !== null && (
        <p className="coverage-figure">
          <strong className="num">{formatPercent(block.net_sales_with_customer_pct)}</strong>
          <span> {t('de las ventas netas tiene cliente identificado')}</span>
        </p>
      )}
      <p className="muted small">
        {t('{percent} de las líneas.', { percent: formatPercent(block.lines_with_customer_pct) })}{' '}
        {t('Sin cliente: {lines} líneas y {amount} de ventas netas.',
           { lines: formatInteger(block.lines_without_customer),
             amount: formatAmount(block.net_sales_without_customer, block.currency) })}
        {' '}{t('Quedan fuera {without} clientes sin ninguna venta y {negative} con ventas netas 0 o negativas.',
                { without: formatInteger(block.excluded_without_sale),
                  negative: formatInteger(block.excluded_without_positive_value) })}
      </p>
      {/* D43: una cobertura por encima del 100 % es correcta; la nota explica por qué. */}
      {block.coverage_note && <p className="notice">{asSentence(block.coverage_note)}.</p>}
      {block.coverage_warning && <div className="notice notice-warn">{t('Aviso: {warning}.', { warning: block.coverage_warning })}</div>}
      {!block.available && (
        <div className="notice notice-warn">
          {t('El RFM y los segmentos no están disponibles: {reason}.', { reason: block.reason ?? '' })}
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
        <h3 id={id}>{t('Segmentos')}</h3>
        <div className="notice">{t('No hay segmentos: {reason}.', { reason: data.reason ?? '' })}</div>
      </section>
    )
  }
  return (
    <>
      <section aria-labelledby={id} className="stack-sm">
        <div className="section-head">
          <h3 id={id}>{t('Segmentos')}</h3>
          <p className="muted small">
            {t('{customers} clientes en {groups} grupos de K-Means, numerados de menor a mayor valor.',
               { customers: formatInteger(data.customers ?? 0), groups: data.k ?? 0 })}{' '}
            {t('Silueta {silhouette} · estabilidad {stability}.',
               { silhouette: formatScore(data.silhouette ?? 0), stability: formatScore(data.stability ?? 0) })}{' '}
            {t('Medianas del grupo; entre paréntesis, las de todos.')}
          </p>
        </div>
        <div className="segment-grid">
          {data.groups.map((group) => (
            <SegmentCard key={group.number} group={group} overall={data.overall!} currency={currency} />
          ))}
        </div>
      </section>
      <section aria-labelledby={limitsId} className="card limitations">
        <h3 id={limitsId} className="card-title">{t('Cómo leer los segmentos')}</h3>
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
  const name = t('Segmento {number}', { number: group.number })
  return (
    <div role="group" aria-label={name} className="card segment">
      <div className="segment-head">
        <span className="segment-name">{name}</span>
        <span className="muted small">{t('Silueta {silhouette}', { silhouette: group.silhouette === null ? '—' : formatScore(group.silhouette) })}</span>
      </div>
      <p className="segment-size">
        <strong className="num">{formatInteger(group.customers)}</strong>
        <span className="muted"> {t('clientes')} · {formatPercent(group.share)}</span>
      </p>
      <div className="segment-share">
        <div className="share-track" aria-hidden="true">
          <div className="share-fill" style={{ width: `${Math.min(100, Number(group.net_sales_share))}%` }} />
        </div>
        <span className="small">{tx('<b>{percent}</b> de las ventas netas', { percent: formatPercent(group.net_sales_share), b: (text) => <strong>{text}</strong> })}</span>
      </div>
      <dl className="segment-measures">
        <div>
          <dt>{t('Última compra')}</dt>
          <dd>{ago(group.recency.median)} <span className="muted">({days(overall.recency.median)})</span></dd>
        </div>
        <div>
          <dt>{t('Pedidos')}</dt>
          <dd>{formatQuantity(group.frequency.median)} <span className="muted">({formatQuantity(overall.frequency.median)})</span></dd>
        </div>
        <div>
          <dt>{t('Ventas netas por cliente')}</dt>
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
  const vars = { days: formatQuantity(value) }
  return Number(value) === 1 ? t('{days} día', vars) : t('{days} días', vars)
}

function ago(value: string): string {
  const vars = { days: formatQuantity(value) }
  return Number(value) === 1 ? t('hace {days} día', vars) : t('hace {days} días', vars)
}

/** «12 – 30 días»; si el rango es un solo valor, «3 pedidos» o «1 pedido». */
function range(group: ScoreGroup, unit: 'days' | 'orders'): string {
  const [min, max] = [String(group.min), String(group.max)]
  if (min === max) {
    if (unit === 'days') return days(min)
    const vars = { orders: formatQuantity(min) }
    return Number(min) === 1 ? t('{orders} pedido', vars) : t('{orders} pedidos', vars)
  }
  const vars = { min: formatQuantity(min), max: formatQuantity(max) }
  return unit === 'days' ? t('{min} – {max} días', vars) : t('{min} – {max} pedidos', vars)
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
        <caption>{t('Puntuaciones R, F y M: clientes en cada una y su rango (5 es lo mejor)')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('Puntuación')}</th>
            <th scope="col">{t('Recencia (última compra)')}</th>
            <th scope="col">{t('Frecuencia (pedidos)')}</th>
            <th scope="col">{t('Valor (ventas netas)')}</th>
          </tr>
        </thead>
        <tbody>
          {[5, 4, 3, 2, 1].map((score) => (
            <tr key={score}>
              <th scope="row" className="cell-title" data-label={t('Puntuación')}>{score}</th>
              <td data-label={t('Recencia')}>{cell(byScore(block.recency, score), (g) => range(g, 'days'))}</td>
              <td data-label={t('Frecuencia')}>{cell(byScore(block.frequency, score), (g) => range(g, 'orders'))}</td>
              <td data-label={t('Valor')}>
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
  const { query: compare, on: comparing } = useRowComparison()
  const sort = useSort<CustomerOrder>('orden', comparing ? [...ORDERS, CHANGE_SORT] : ORDERS, 'net_sales')
  const { order, direction } = sort
  const id = `customer-list-${currency}`
  const filterId = `segment-filter-${currency}`
  const customers = useInfiniteQuery({
    queryKey: ['segment-customers', company.id, currency, period, segment, order, direction, compare],
    queryFn: ({ pageParam }) => api.listSegmentCustomers(company.id, period, currency, {
      segment: segment ?? undefined, order, direction, cursor: pageParam, limit: PAGE_SIZE, ...compare,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = customers.data?.pages.flatMap((page) => page.items) ?? []
  const comparison = customers.data?.pages[0].comparison
  const withCompared = Boolean(comparison?.date_from)

  return (
    <section aria-labelledby={id} className="stack-sm">
      <h3 id={id}>{t('Lista de clientes')}</h3>
      <div className="customers-controls">
        {segments > 0 && (
          <div className="field customers-filter">
            <label htmlFor={filterId}>{t('Segmento')}</label>
            <select id={filterId} className="select" value={segment ?? ''}
                    onChange={(e) => setSegment(e.target.value ? Number(e.target.value) : null)}>
              <option value="">{t('Todos')}</option>
              {Array.from({ length: segments }, (_, i) => i + 1).map((n) => (
                <option key={n} value={n}>{t('Segmento {number}', { number: n })}</option>
              ))}
            </select>
          </div>
        )}
      </div>
      {items.length > 0 && (
        <ExportButtons company={company} table="segments/customers" what={t('clientes en {currency}', { currency })}
                       scope={period} currency={currency} query={{ order: EXPORT_ORDERS.find((id) => id === order), segment: segment ?? undefined, ...compare }} />
      )}
      {items.length > 0 && (
        <ContactDownload company={company} list={{ kind: 'segment', scope: period, currency, segment: segment ?? undefined }}
                         title={segment === null ? t('Correos de los clientes de la lista, para Mailchimp o Klaviyo')
                           : t('Correos del segmento {number}, para Mailchimp o Klaviyo', { number: segment })} />
      )}
      <ErrorMessage error={customers.error} />
      <ComparisonNote comparison={comparison} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('clientes en {currency}', { currency })} />
        <table className="table table-records records-wide" aria-busy={customers.isFetching}>
          <caption>{t('Clientes en {currency}, {order}', { currency, order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="customer">{t('Cliente')}</SortHeader>
              <SortHeader sort={sort} id="last_purchase">{t('Última compra')}</SortHeader>
              <SortHeader sort={sort} id="recency" className="num">{t('Días')}</SortHeader>
              <SortHeader sort={sort} id="orders" className="num">{t('Pedidos')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
              {withCompared && <ComparedHeaders sort={sort} />}
              <SortHeader sort={sort} id="r" className="num"><abbr title={t('Recencia')}>R</abbr></SortHeader>
              <SortHeader sort={sort} id="f" className="num"><abbr title={t('Frecuencia')}>F</abbr></SortHeader>
              <SortHeader sort={sort} id="m" className="num"><abbr title={t('Valor')}>M</abbr></SortHeader>
              <SortHeader sort={sort} id="segment" className="num">{t('Segmento')}</SortHeader>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.customer_ref}>
                <td className="cell-title"><Link to={customerPath(company, c.customer_ref, currency, period)}>{c.customer_ref}</Link></td>
                <td className="nowrap" data-label={t('Última compra')}>{c.last_purchase === null ? '—' : formatDate(c.last_purchase)}</td>
                <td className="num" data-label={t('Días')}>{c.recency_days === null ? '—' : formatInteger(c.recency_days)}</td>
                <td className="num" data-label={t('Pedidos')}>{formatInteger(c.frequency)}</td>
                <td className="num cell-main" data-unit={currency}>{formatAmount(c.monetary)}</td>
                {withCompared && <ComparedCells compared={c.compared} />}
                <td className="num" data-label="R">{c.r_score ?? '—'}</td>
                <td className="num" data-label="F">{c.f_score ?? '—'}</td>
                <td className="num" data-label="M">{c.m_score ?? '—'}</td>
                <td className="num" data-label={t('Segmento')}>{c.segment ?? '—'}</td>
              </tr>
            ))}
            {customers.isSuccess && items.length === 0 && (
              <tr><td colSpan={withCompared ? 11 : 9} className="muted">{t('No hay clientes que mostrar.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {customers.isPending && <p className="muted">{t('Cargando clientes…')}</p>}
      {customers.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={customers.isFetchingNextPage}
                  onClick={() => void customers.fetchNextPage()}>
            {t('Ver más clientes')}
          </button>
        </div>
      )}
    </section>
  )
}
