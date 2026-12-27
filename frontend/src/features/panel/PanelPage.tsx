/**
 * Tarea 4.4: panel general (InsightFlow.md §7.1).
 *
 * Todas las cifras salen de la API: aquí solo se eligen las fechas y se da
 * formato. Cada moneda va en su bloque, sin convertir ni sumar (D24); la
 * variación llega calculada (D26), frente al periodo anterior, al mismo del año
 * anterior (D74) o a otras fechas (D86), y el periodo inicial es el de D27.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, Comparison, Evolution, IndicatorSummary, WhyChanged } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExampleNotice } from '../example/ExampleNotice'
import { FirstSteps } from '../example/FirstSteps'
import { ForecastSection } from '../forecast/ForecastSection'
import { MarginCard } from '../margins/Margin'
import { SegmentedField } from '../../components/SegmentedField'
import { formatDateRange } from '../../format'
import { options, t, tn } from '../../i18n'
import { canImport, trialEnded } from '../../permissions'
import { TargetCard } from '../targets/TargetCard'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { CompareDates } from './CompareDates'
import { FilterBar } from './FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { KpiTile, type KpiKind } from './KpiTile'
import { autoGranularity, periodFromAddress, type Granularity } from './period'
import { useComparison } from './useComparison'
import { usePeriod } from './usePeriod'
import { Provenance } from './Provenance'
import { WhyChangedCard } from './WhyChanged'
import './Panel.css'

// Recharts pesa más que el resto de la aplicación: se descarga aparte, al abrir el panel.
const EvolutionChart = lazy(() => import('./EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

export function PanelPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>{t('Panel general')}</h1>
        <p className="muted">{t('Ventas confirmadas de {name}, por días de {timezone}.', { name: company.name, timezone: company.timezone })}</p>
      </header>
      <ExampleNotice company={company} />
      <TargetCard company={company} />
      {coverage.isPending && <p className="muted">{t('Cargando…')}</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <PanelBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        // En la de ejemplo no hay pasos que dar: solo le faltan sus ventas.
        : company.is_example ? <NoSales company={company} /> : <FirstSteps company={company} />)}
    </>
  )
}

export function NoSales({ company }: { company: Company }) {
  return (
    <div className="card empty-state">
      <h2>{t('Aún no hay ventas confirmadas')}</h2>
      <p className="muted">
        {t('Las cifras aparecen cuando se importa un archivo de ventas, se revisa la carga y se confirma.')}
      </p>
      {canImport(company)
        ? <Link to={`/empresas/${company.id}/importar`} className="btn btn-primary">{t('Importar un archivo')}</Link>
        : !trialEnded(company) && !company.is_example && <p className="muted">{t('Tu rol no permite importar: pide a un administrador de la empresa que lo haga.')}</p>}
    </div>
  )
}

const COMPARISONS = options<{ id: Comparison, label: string }, 'label'>([
  { id: 'previous', label: 'Periodo anterior' },
  { id: 'year', label: 'Mismo periodo del año anterior' },
  { id: 'custom', label: 'Otras fechas' },
], 'label')

function PanelBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  // T30: sin elección del usuario, la agrupación depende de la duración del periodo.
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  const [params] = useSearchParams()
  const periodState = usePeriod({ first, last }, periodFromAddress(params) ?? 'last30',
                                () => setChosenGranularity(null))
  const [place, setPlace] = usePlace()
  const { comparison, other, choose } = useComparison()
  const period: Scope = { ...periodState.period, ...place }
  const granularity = chosenGranularity ?? autoGranularity(period)

  const summary = useQuery({
    queryKey: ['indicators', company.id, period, comparison, other],
    queryFn: () => api.getIndicators(company.id, period,
                                     comparison === 'previous' ? undefined : comparison, other),
    // Al cambiar de periodo, las cifras anteriores siguen a la vista hasta que llegan las nuevas.
    placeholderData: keepPreviousData,
  })
  const evolution = useQuery({
    queryKey: ['evolution', company.id, period, granularity],
    queryFn: () => api.getEvolution(company.id, period, granularity),
    placeholderData: keepPreviousData,
  })

  // D108: solo hay algo que explicar cuando hay con qué comparar.
  const why = useQuery({
    queryKey: ['why', company.id, period, comparison, other],
    queryFn: () => api.getWhyChanged(company.id, period,
                                     comparison === 'previous' ? undefined : comparison, other),
    enabled: Boolean(summary.data?.previous),
    placeholderData: keepPreviousData,
  })

  // «Otras fechas» empieza por las que ya se comparaban, para cambiarlas desde ahí.
  function comparedNow() {
    const previous = summary.data?.previous
    return previous ? { from: previous.date_from, to: previous.date_to } : periodState.period
  }

  const chart = {
    evolution: evolution.data, loading: evolution.isFetching, error: evolution.error,
    period, granularity, onGranularity: setChosenGranularity,
  }

  return (
    <div className="stack panel">
      <FilterBar state={periodState} saved={<SavedViews company={company} screen="panel" period={periodState} />}>
        <PlaceFilter company={company} period={period} value={place} onChange={setPlace} />
        <SegmentedField label={t('Comparar con')} options={COMPARISONS} value={comparison}
                        onChange={(next) => choose(next, other ?? comparedNow())} />
        {other && <CompareDates key={`${other.from}|${other.to}`} value={other}
                                onApply={(dates) => choose('custom', dates)} />}
      </FilterBar>
      <ErrorMessage error={summary.error} />
      <ErrorMessage error={why.error} />
      {summary.data && (
        <Summary company={company} data={summary.data} busy={summary.isFetching} chart={chart}
                 why={summary.data.previous ? why.data : undefined} />
      )}
      {/* D112: aparte de lo real y sin depender del periodo elegido. */}
      <ForecastSection company={company} place={place} />
      <Provenance company={company} period={period} />
    </div>
  )
}

const KINDS: KpiKind[] = ['net_sales', 'orders', 'units', 'average_order_value']

type ChartState = {
  evolution: Evolution | undefined
  loading: boolean
  error: Error | null
  period: Scope
  granularity: Granularity
  onGranularity: (granularity: Granularity) => void
}

function Summary({ company, data, busy, chart, why }: {
  company: Company, data: IndicatorSummary, busy: boolean, chart: ChartState,
  why: WhyChanged | undefined,
}) {
  const currencies = data.current.by_currency
  return (
    <div className="stack panel-summary" aria-busy={busy}>
      <p className="period-summary">
        <strong>{formatDateRange(data.current.date_from, data.current.date_to)}</strong>
        <PlaceSummary company={company} period={chart.period} place={chart.period} />
        {data.previous
          ? <span className="muted"> · {t('frente a {range}', { range: formatDateRange(data.previous.date_from, data.previous.date_to) })}</span>
          : data.comparison_unavailable_reason
            && <span className="muted"> · {t('Sin comparación: {reason}', { reason: data.comparison_unavailable_reason })}</span>}
      </p>
      {data.length_warning && <div className="notice">{data.length_warning}</div>}

      {currencies.length === 0 && (
        <div className="notice">{noSalesMessage(chart.period)}</div>
      )}
      {currencies.length > 1 && (
        <div className="notice">
          {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
              'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
              { n: currencies.length })}
        </div>
      )}

      {currencies.map((current) => {
        const previous = data.previous?.by_currency.find((c) => c.currency === current.currency)
        const changes = data.changes?.find((c) => c.currency === current.currency)
        const margin = data.margins?.find((m) => m.currency === current.currency)
        const reasons = why?.by_currency.find((w) => w.currency === current.currency)
        const headingId = `currency-${current.currency}`
        return (
          <section key={current.currency} aria-labelledby={headingId} className="currency-block">
            <h2 id={headingId}>{t('Ventas en {currency}', { currency: current.currency })}</h2>
            <div className="kpi-grid">
              {KINDS.map((kind) => (
                <KpiTile key={kind} kind={kind} currency={current.currency}
                         current={current[kind]} previous={previous?.[kind]}
                         change={changes?.[kind]} definition={data.definitions[kind]} />
              ))}
            </div>
            {margin && (
              <MarginCard currency={current.currency} current={margin.current} previous={margin.previous}
                          definition={data.definitions.margin} />
            )}
            {why && reasons && <WhyChangedCard why={reasons} definitions={why.definitions} />}
            <Suspense fallback={<div className="card chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
              <EvolutionChart
                currency={current.currency}
                series={chart.evolution?.series.find((s) => s.currency === current.currency)}
                period={chart.period}
                granularity={chart.evolution?.granularity as Granularity ?? chart.granularity}
                chosenGranularity={chart.granularity} onGranularity={chart.onGranularity}
                definition={chart.evolution?.definition} loading={chart.loading} error={chart.error} />
            </Suspense>
          </section>
        )
      })}
    </div>
  )
}
