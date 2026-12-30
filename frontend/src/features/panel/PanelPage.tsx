/**
 * «Hoy»: cómo va el periodo y qué mirar primero (InsightFlow.md §7.1).
 *
 * Todas las cifras salen de la API: aquí solo se eligen las fechas y se da formato. Cada moneda
 * va en su bloque, sin convertir ni sumar (D24). Lo que se ve al entrar es D125; las cuatro
 * partes nuevas, D131.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useState, type ReactNode } from 'react'
import { useApi } from '../../api/context'
import type { Company, CurrencyWhy } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { Loading } from '../../components/Loading'
import { useScreen } from '../../components/useScreen'
import { formatDateRange } from '../../format'
import { t, tn } from '../../i18n'
import { ExampleNotice } from '../example/ExampleNotice'
import { FirstSteps } from '../example/FirstSteps'
import { ForecastSection } from '../forecast/ForecastSection'
import { PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage } from '../geography/usePlace'
import { MarginCard } from '../margins/Margin'
import { SavedViews } from '../saved/SavedViews'
import { AttentionList } from '../today/AttentionList'
import { than } from '../today/headline'
import { MoversMap } from '../today/MoversMap'
import { PlaceTargets } from '../today/PlaceTargets'
import { TodayHeader } from '../today/TodayHeader'
import { isMonth, useCoverage, useToday, type Coverage } from '../today/useToday'
import { FilterBar } from './FilterBar'
import { KpiTile, type KpiKind } from './KpiTile'
import { NoSales } from './NoSales'
import { daysIn, type Granularity } from './period'
import { Provenance } from './Provenance'
import { useGranularity } from './usePeriod'
import { WhyChangedCard } from './WhyChanged'
import './Panel.css'
import '../today/Today.css'

// Recharts pesa más que el resto de la aplicación: se descarga aparte, al abrir el panel.
const EvolutionChart = lazy(() => import('./EvolutionChart').then((m) => ({ default: m.EvolutionChart })))
const PaceChart = lazy(() => import('../today/PaceChart').then((m) => ({ default: m.PaceChart })))

export function PanelPage({ company }: { company: Company }) {
  const { data, isPending, error } = useCoverage(company)
  // La cabecera y las cifras salen a la vez, para que nada salte; ya abiertas, no se vuelven a ocultar.
  const [openedFor, setOpenedFor] = useState<string | null>(null)
  const opened = openedFor === company.id
  const coverage = data?.first_day && data.last_day ? { first: data.first_day, last: data.last_day } : null
  return (
    <>
      <TodayHeader company={company} coverage={coverage} opened={opened} pending={isPending} />
      <ErrorMessage error={error} />
      {isPending && <Loading shape="page" />}
      {coverage && <PanelBody company={company} coverage={coverage} opened={opened} onReady={setOpenedFor} />}
      {data && !coverage && (
        <>
          <ExampleNotice company={company} />
          {/* En la de ejemplo no hay pasos que dar: solo le faltan sus ventas. */}
          {company.is_example ? <NoSales company={company} /> : <FirstSteps company={company} />}
        </>
      )}
    </>
  )
}

const KINDS: KpiKind[] = ['net_sales', 'orders', 'units', 'average_order_value']

/** Con más días, sumar día a día no enseña nada: queda la evolución por meses. */
const MOST_PACE_DAYS = 366

function PanelBody({ company, coverage, opened, onReady }: {
  company: Company, coverage: Coverage, opened: boolean, onReady: (companyId: string) => void,
}) {
  const api = useApi()
  const phone = useScreen() === 'phone'
  const today = useToday(company, coverage)
  const { periodState, compared, place, setPlace, scope, summary, why, explain, ready, data } = today
  const [granularity, chooseGranularity] = useGranularity(periodState.period)
  const { query, comparison } = compared

  useEffect(() => { if (ready) onReady(company.id) }, [ready, onReady, company.id])

  const evolution = useQuery({
    queryKey: ['evolution', company.id, scope, granularity],
    queryFn: () => api.getEvolution(company.id, scope, granularity),
    placeholderData: keepPreviousData,
  })
  const movers = useQuery({
    queryKey: ['movers', company.id, scope, query],
    queryFn: () => api.getMovers(company.id, scope, query),
    placeholderData: keepPreviousData,
  })
  const hasPace = daysIn(periodState.period) <= MOST_PACE_DAYS
  const pace = useQuery({
    queryKey: ['pace', company.id, scope, query],
    queryFn: () => api.getPace(company.id, scope, query),
    enabled: hasPace,
    placeholderData: keepPreviousData,
  })

  const attention = <AttentionList company={company} place={place} lastDay={coverage.last}
                                   otherPeriod={!isMonth(periodState.period, coverage.last)} />
  const currencies = data?.current.by_currency ?? []
  const { date_from: otherFrom, date_to: otherTo } = pace.data?.comparison ?? {}
  const compareWith = otherFrom && otherTo ? than(comparison, { period: periodState.period, preset: null, lastDay: coverage.last },
    { from: otherFrom, to: otherTo }) : null

  function blockOf(currency: string, index: number) {
    const current = currencies[index]
    const previous = data!.previous?.by_currency.find((c) => c.currency === currency)
    const changes = data!.changes?.find((c) => c.currency === currency)
    const margin = data!.margins?.find((m) => m.currency === currency)
    const map = movers.data?.by_currency.find((block) => block.currency === currency)
    const month = hasPace ? pace.data?.by_currency.find((block) => block.currency === currency) : undefined
    const reasons: CurrencyWhy | undefined = explain ? why.data?.by_currency.find((w) => w.currency === currency) : undefined
    const chart = (
      <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
        <EvolutionChart
          currency={currency}
          series={evolution.data?.series.find((s) => s.currency === currency)}
          period={scope}
          granularity={evolution.data?.granularity as Granularity ?? granularity}
          chosenGranularity={granularity} onGranularity={chooseGranularity}
          definition={evolution.data?.definition} loading={evolution.isFetching} error={evolution.error} />
      </Suspense>
    )
    const mapPart = map && map.rows.length > 0
      ? <MoversMap company={company} block={map} movers={movers.data!} comparison={comparison} />
      : movers.isPending ? <Loading shape="map" /> : null
    // Lo que hay que mirar es de toda la empresa: va una vez, en el primer bloque.
    const matters = index === 0 ? attention : null

    return (
      <section key={currency} aria-labelledby={`currency-${currency}`} className="currency-block">
        <h2 id={`currency-${currency}`} className={currencies.length === 1 ? 'visually-hidden' : ''}>
          {t('Ventas en {currency}', { currency })}
        </h2>
        <Row first={phone ? matters : mapPart} second={phone ? mapPart : matters} />
        <Row first={!hasPace ? chart
          : month ? (
            <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
              <PaceChart block={month} pace={pace.data!} comparison={comparison} than={compareWith} />
            </Suspense>
          ) : pace.isPending ? <Loading shape="chart" /> : null}
             second={reasons ? <WhyChangedCard why={reasons} definitions={why.data!.definitions} /> : null} />
        <div className="today-figures">
          <h3>{t('Las cifras del periodo')}</h3>
          <p className="today-sub">
            <strong>{formatDateRange(data!.current.date_from, data!.current.date_to)}</strong>
            <PlaceSummary company={company} period={scope} place={scope} />
            {data!.previous && `, ${t('frente a {range}', { range: formatDateRange(data!.previous.date_from, data!.previous.date_to) })}`}
          </p>
          <div className={`kpi-grid ${margin ? 'kpi-grid-5' : ''}`}>
            {KINDS.map((kind) => (
              <KpiTile key={kind} kind={kind} currency={currency}
                       current={current[kind]} previous={previous?.[kind]}
                       change={changes?.[kind]} definition={data!.definitions[kind]} />
            ))}
            {margin && (
              <MarginCard currency={currency} current={margin.current} previous={margin.previous}
                          definition={data!.definitions.margin} />
            )}
          </div>
        </div>
        {hasPace && chart}
      </section>
    )
  }

  // Si fallan las cifras, los filtros siguen ahí, para probar con otros.
  if (!opened && !summary.error) return <Loading shape="page" />

  return (
    <div className="stack panel today">
      <FilterBar company={company} state={periodState} comparison={compared} place={[place, setPlace]}
                 saved={<SavedViews company={company} screen="panel" period={periodState} />} />
      <ExampleNotice company={company} />
      {[summary, why, movers, pace].map(({ error }, index) => <ErrorMessage key={index} error={error} />)}
      {opened && data && (
        <div className="panel-summary" aria-busy={summary.isFetching}>
          {data.length_warning && <div className="notice">{data.length_warning}</div>}
          {currencies.length === 0 && <><div className="notice">{noSalesMessage(scope)}</div>{attention}</>}
          {currencies.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: currencies.length })}
            </div>
          )}
          {currencies.map(({ currency }, index) => blockOf(currency, index))}
          <PlaceTargets company={company} coverage={coverage} />
        </div>
      )}
      {/* D112: aparte de lo real y sin depender del periodo elegido. */}
      <ForecastSection company={company} place={place} />
      <Provenance company={company} period={scope} />
    </div>
  )
}

/** Dos partes, la ancha y la estrecha; si falta una, la otra ocupa toda la fila. */
function Row({ first, second }: { first: ReactNode, second: ReactNode }) {
  if (!first && !second) return null
  return <div className={first && second ? 'today-row' : 'today-row today-row-one'}>{first}{second}</div>
}
