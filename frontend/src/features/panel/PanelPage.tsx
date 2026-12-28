/**
 * «Hoy»: el resumen del periodo (InsightFlow.md §7.1).
 *
 * Todas las cifras salen de la API: aquí solo se eligen las fechas y se da
 * formato. Cada moneda va en su bloque, sin convertir ni sumar (D24); la
 * variación llega calculada (D26), frente al periodo anterior, al mismo del año
 * anterior (D74) o a otras fechas (D86). Lo que se ve al entrar es D125.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { useApi } from '../../api/context'
import type { Company, Evolution, IndicatorSummary, WhyChanged } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { ExampleNotice } from '../example/ExampleNotice'
import { FirstSteps } from '../example/FirstSteps'
import { ForecastSection } from '../forecast/ForecastSection'
import { MarginCard } from '../margins/Margin'
import { formatDateRange } from '../../format'
import { t, tn } from '../../i18n'
import { TargetCard } from '../targets/TargetCard'
import { useTargetProgress } from '../targets/useTargetProgress'
import { useComparison } from '../filters/useComparison'
import { PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { AnalysisPage } from './AnalysisPage'
import { FilterBar } from './FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { KpiTile, type KpiKind } from './KpiTile'
import type { Granularity } from './period'
import { useGranularity, usePeriod } from './usePeriod'
import { Provenance } from './Provenance'
import { WhyChangedCard } from './WhyChanged'
import './Panel.css'

// Recharts pesa más que el resto de la aplicación: se descarga aparte, al abrir el panel.
const EvolutionChart = lazy(() => import('./EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

export function PanelPage({ company }: { company: Company }) {
  const target = useTargetProgress(company)
  return (
    <AnalysisPage company={company} title={t('Hoy')}
                  description={t('Ventas confirmadas de {name}, por días de {timezone}.', { name: company.name, timezone: company.timezone })}
                  waiting={target.isPending && target.failureCount === 0}
                  before={<><ExampleNotice company={company} /><TargetCard company={company} /></>}
                  // En la de ejemplo no hay pasos que dar: solo le faltan sus ventas.
                  noSales={company.is_example ? undefined : <FirstSteps company={company} />}>
      {(coverage) => <PanelBody company={company} {...coverage} />}
    </AnalysisPage>
  )
}

function PanelBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const periodState = usePeriod({ first, last })
  const [granularity, chooseGranularity] = useGranularity(periodState.period)
  const [place, setPlace] = usePlace()
  const compared = useComparison(periodState)
  const { comparison, other } = compared
  const comparing = comparison !== 'none'
  const compare = comparison === 'previous' || comparison === 'none' ? undefined : comparison
  const period: Scope = { ...periodState.period, ...place }

  const summary = useQuery({
    queryKey: ['indicators', company.id, period, compare, other],
    queryFn: () => api.getIndicators(company.id, period, compare, other),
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
    queryKey: ['why', company.id, period, compare, other],
    queryFn: () => api.getWhyChanged(company.id, period, compare, other),
    enabled: comparing && Boolean(summary.data?.previous),
    placeholderData: keepPreviousData,
  })

  const chart = {
    evolution: evolution.data, loading: evolution.isFetching, error: evolution.error,
    period, granularity, onGranularity: chooseGranularity,
  }

  return (
    <div className="stack panel">
      <FilterBar company={company} state={periodState} comparison={compared} place={[place, setPlace]}
                 saved={<SavedViews company={company} screen="panel" period={periodState} />} />
      <ErrorMessage error={summary.error} />
      <ErrorMessage error={why.error} />
      {summary.isPending && <Loading shape="page" />}
      {summary.data && (
        <Summary company={company} data={comparing ? summary.data : withoutComparison(summary.data)}
                 busy={summary.isFetching} chart={chart}
                 why={comparing && summary.data.previous ? why.data : undefined} />
      )}
      {/* D112: aparte de lo real y sin depender del periodo elegido. */}
      <ForecastSection company={company} place={place} />
      <Provenance company={company} period={period} />
    </div>
  )
}

/** La API compara siempre: si se ha elegido no comparar, no se enseña. */
function withoutComparison(data: IndicatorSummary): IndicatorSummary {
  return {
    ...data, previous: null, changes: null, comparison_unavailable_reason: null, length_warning: null,
    margins: data.margins?.map((margin) => ({ ...margin, previous: null })),
  }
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
            <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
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
