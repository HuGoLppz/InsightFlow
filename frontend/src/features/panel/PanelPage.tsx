/**
 * Tarea 4.4: panel general (InsightFlow.md §7.1).
 *
 * Todas las cifras salen de la API: aquí solo se eligen las fechas y se da
 * formato. Cada moneda va en su bloque, sin convertir ni sumar (D24); la
 * variación llega calculada (D26) y el periodo inicial es el de D27.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, Evolution, IndicatorSummary } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDate } from '../../format'
import { canImport } from '../../permissions'
import { KpiTile, type KpiKind } from './KpiTile'
import {
  autoGranularity, PRESETS, presetPeriod, type Granularity, type Period, type Preset,
} from './period'
import { Provenance } from './Provenance'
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
        <h1>Panel general</h1>
        <p className="muted">Ventas confirmadas de {company.name}, por días de {company.timezone}.</p>
      </header>
      {coverage.isPending && <p className="muted">Cargando…</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <PanelBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        : <NoSales company={company} />)}
    </>
  )
}

function NoSales({ company }: { company: Company }) {
  return (
    <div className="card empty-state">
      <h2>Aún no hay ventas confirmadas</h2>
      <p className="muted">
        El panel se llena cuando se importa un archivo de ventas, se revisa la carga y se confirma.
      </p>
      {canImport(company.role)
        ? <Link to={`/empresas/${company.id}/importar`} className="btn btn-primary">Importar un archivo</Link>
        : <p className="muted">Tu rol no permite importar: pide a un administrador de la empresa que lo haga.</p>}
    </div>
  )
}

type Selection = { preset: Preset } | { custom: Period }

function PanelBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const coverage = { first, last }
  const [selection, setSelection] = useState<Selection>({ preset: 'last30' })
  const period = 'preset' in selection ? presetPeriod(selection.preset, coverage) : selection.custom
  const [draft, setDraft] = useState<Period>(period)
  // T30: sin elección del usuario, la agrupación depende de la duración del periodo.
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  const granularity = chosenGranularity ?? autoGranularity(period)

  const summary = useQuery({
    queryKey: ['indicators', company.id, period.from, period.to],
    queryFn: () => api.getIndicators(company.id, period),
    // Al cambiar de periodo, las cifras anteriores siguen a la vista hasta que llegan las nuevas.
    placeholderData: keepPreviousData,
  })
  const evolution = useQuery({
    queryKey: ['evolution', company.id, period.from, period.to, granularity],
    queryFn: () => api.getEvolution(company.id, period, granularity),
    placeholderData: keepPreviousData,
  })

  function choosePreset(preset: Preset) {
    setSelection({ preset })
    setDraft(presetPeriod(preset, coverage))
    setChosenGranularity(null)
  }

  function submitCustom(event: FormEvent) {
    event.preventDefault()
    setSelection({ custom: draft })
    setChosenGranularity(null)
  }

  const chart = {
    evolution: evolution.data, loading: evolution.isFetching, error: evolution.error,
    period, granularity, onGranularity: setChosenGranularity,
  }

  const draftValid = Boolean(draft.from && draft.to) && draft.from <= draft.to

  return (
    <div className="stack panel">
      <div className="period-bar">
        <div className="segmented" role="group" aria-label="Atajos de periodo">
          {PRESETS.map(({ id, label }) => (
            <button key={id} type="button" className="segmented-item"
                    aria-pressed={'preset' in selection && selection.preset === id}
                    onClick={() => choosePreset(id)}>
              {label}
            </button>
          ))}
        </div>
        <form className="period-form" onSubmit={submitCustom}>
          <div className="field">
            <label htmlFor="period-from">Desde</label>
            <input id="period-from" type="date" className="input" value={draft.from}
                   onChange={(e) => setDraft({ ...draft, from: e.target.value })} />
          </div>
          <div className="field">
            <label htmlFor="period-to">Hasta</label>
            <input id="period-to" type="date" className="input" value={draft.to}
                   onChange={(e) => setDraft({ ...draft, to: e.target.value })} />
          </div>
          <button type="submit" className="btn btn-secondary" disabled={!draftValid}>Ver periodo</button>
        </form>
      </div>
      <p className="muted small">
        Hay ventas confirmadas del {formatDate(first)} al {formatDate(last)}.
        Los atajos cuentan hasta el último día con ventas.
      </p>

      <ErrorMessage error={summary.error} />
      {summary.data && <Summary data={summary.data} busy={summary.isFetching} chart={chart} />}
      <Provenance company={company} period={period} />
    </div>
  )
}

const KINDS: KpiKind[] = ['net_sales', 'orders', 'units', 'average_order_value']

type ChartState = {
  evolution: Evolution | undefined
  loading: boolean
  error: Error | null
  period: Period
  granularity: Granularity
  onGranularity: (granularity: Granularity) => void
}

function Summary({ data, busy, chart }: { data: IndicatorSummary, busy: boolean, chart: ChartState }) {
  const currencies = data.current.by_currency
  return (
    <div className="stack panel-summary" aria-busy={busy}>
      <p className="period-summary">
        <strong>{formatDate(data.current.date_from)} – {formatDate(data.current.date_to)}</strong>
        {data.previous
          ? <span className="muted"> · frente a {formatDate(data.previous.date_from)} – {formatDate(data.previous.date_to)}</span>
          : data.comparison_unavailable_reason
            && <span className="muted"> · Sin comparación: {data.comparison_unavailable_reason}</span>}
      </p>

      {currencies.length === 0 && (
        <div className="notice">No hay ventas confirmadas en este periodo.</div>
      )}
      {currencies.length > 1 && (
        <div className="notice">
          Hay ventas en {currencies.length} monedas. Cada una se muestra aparte: los importes
          de monedas distintas no se convierten ni se suman.
        </div>
      )}

      {currencies.map((current) => {
        const previous = data.previous?.by_currency.find((c) => c.currency === current.currency)
        const changes = data.changes?.find((c) => c.currency === current.currency)
        const headingId = `currency-${current.currency}`
        return (
          <section key={current.currency} aria-labelledby={headingId} className="currency-block">
            <h2 id={headingId}>Ventas en {current.currency}</h2>
            <div className="kpi-grid">
              {KINDS.map((kind) => (
                <KpiTile key={kind} kind={kind} currency={current.currency}
                         current={current[kind]} previous={previous?.[kind]}
                         change={changes?.[kind]} definition={data.definitions[kind]} />
              ))}
            </div>
            <Suspense fallback={<div className="card chart-placeholder muted">Cargando el gráfico…</div>}>
              <EvolutionChart
                currency={current.currency}
                series={chart.evolution?.series.find((s) => s.currency === current.currency)}
                period={chart.period} granularity={chart.granularity} onGranularity={chart.onGranularity}
                definition={chart.evolution?.definition} loading={chart.loading} error={chart.error} />
            </Suspense>
          </section>
        )
      })}
    </div>
  )
}
