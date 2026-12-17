/**
 * Tarea 4.5: evolución de las ventas netas de una moneda (T30).
 *
 * Columnas por día, semana o mes con Recharts. Los colores salen de los tokens
 * de app.css mediante clases (Panel.css). La tabla de debajo da los mismos datos
 * para quien no ve el gráfico, con los importes formateados desde el texto exacto
 * de la API; el gráfico usa `Number()` solo para dibujar.
 */

import { useId } from 'react'
import {
  Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { EvolutionSeries } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate } from '../../format'
import { isPartial, type Granularity, type Period } from './period'

const GRANULARITIES: { id: Granularity, label: string }[] = [
  { id: 'day', label: 'Día' },
  { id: 'week', label: 'Semana' },
  { id: 'month', label: 'Mes' },
]

type Props = {
  currency: string
  /** Por defecto, «Evolución de las ventas netas»; un país o un producto lo nombran. */
  title?: string
  series: EvolutionSeries | undefined
  period: Period
  granularity: Granularity
  onGranularity: (granularity: Granularity) => void
  definition: string | undefined
  loading: boolean
  error: Error | null
}

type Datum = { start: string, value: number, amount: string, partial: boolean }

export function EvolutionChart({
  currency, title = 'Evolución de las ventas netas', series, period, granularity, onGranularity,
  definition, loading, error,
}: Props) {
  const titleId = useId()
  const data: Datum[] = (series?.points ?? []).map((point) => ({
    start: point.period_start,
    value: Number(point.net_sales),
    amount: point.net_sales,
    partial: isPartial(point.period_start, granularity, period),
  }))
  const anyPartial = data.some((d) => d.partial)

  return (
    <section className="card chart-card" aria-labelledby={titleId}>
      <div className="chart-head">
        <div>
          <h3 id={titleId}>{title}</h3>
          {definition && <p className="muted small">{definition}</p>}
        </div>
        <div className="segmented" role="group" aria-label="Agrupar por">
          {GRANULARITIES.map(({ id, label }) => (
            <button key={id} type="button" className="segmented-item"
                    aria-pressed={granularity === id} onClick={() => onGranularity(id)}>
              {label}
            </button>
          ))}
        </div>
      </div>

      <ErrorMessage error={error} />
      {loading && !series && <div className="chart-placeholder muted">Cargando…</div>}
      {!loading && !error && data.length === 0 && (
        <p className="notice">No hay ventas en {currency} en este periodo.</p>
      )}

      {data.length > 0 && (
        <>
          <div className="chart" aria-hidden="true">
            <ResponsiveContainer width="100%" height={260} initialDimension={{ width: 800, height: 260 }}>
              <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barCategoryGap="18%">
                <CartesianGrid vertical={false} className="chart-grid" />
                <XAxis dataKey="start" tickFormatter={(start: string) => shortLabel(start, granularity)}
                       tickLine={false} axisLine={false} minTickGap={12} className="chart-axis" />
                <YAxis tickFormatter={compactAmount} tickLine={false} axisLine={false} width={64}
                       className="chart-axis" />
                <ReferenceLine y={0} className="chart-zero" />
                <Tooltip isAnimationActive={false}
                         content={({ active, payload }) => (
                           <ChartTooltip active={active} datum={payload?.[0]?.payload as Datum | undefined}
                                         granularity={granularity} currency={currency} />
                         )} />
                <Bar dataKey="value" radius={[3, 3, 0, 0]} maxBarSize={48} isAnimationActive={!prefersReducedMotion()}>
                  {data.map((d) => <Cell key={d.start} className={d.partial ? 'bar bar-partial' : 'bar'} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          {anyPartial && (
            <p className="muted small chart-note">
              <span className="swatch swatch-partial" aria-hidden="true" /> Las columnas más claras son
              periodos incompletos: el periodo elegido solo cubre una parte de esa semana o ese mes.
            </p>
          )}
          <details className="chart-table">
            <summary>Ver los datos en una tabla</summary>
            <div className="table-wrap">
              <table className="table">
                <caption className="visually-hidden">Ventas netas por periodo, en {currency}</caption>
                <thead>
                  <tr>
                    <th scope="col">Periodo</th>
                    <th scope="col" className="num">Ventas netas</th>
                  </tr>
                </thead>
                <tbody>
                  {data.map((d) => (
                    <tr key={d.start}>
                      <td>{longLabel(d.start, granularity)}{d.partial && ' (incompleto)'}</td>
                      <td className="num">{formatAmount(d.amount, currency)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </section>
  )
}

function ChartTooltip({ active, datum, granularity, currency }: {
  active?: boolean, datum?: Datum, granularity: Granularity, currency: string,
}) {
  if (!active || !datum) return null
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{longLabel(datum.start, granularity)}</p>
      <p className="chart-tooltip-value">{formatAmount(datum.amount, currency)}</p>
      {datum.partial && <p className="chart-tooltip-note">Incompleto: solo cuenta la parte del periodo elegido.</p>}
    </div>
  )
}

// Las fechas de los periodos son días sin hora: se formatean en UTC para no
// depender de la zona horaria del navegador.
const monthShort = new Intl.DateTimeFormat('es-ES', { month: 'short', year: 'numeric', timeZone: 'UTC' })
const monthLong = new Intl.DateTimeFormat('es-ES', { month: 'long', year: 'numeric', timeZone: 'UTC' })
const compact = new Intl.NumberFormat('es-ES', { notation: 'compact', maximumFractionDigits: 1 })

function utc(isoDate: string): Date {
  return new Date(`${isoDate}T00:00:00Z`)
}

function shortLabel(start: string, granularity: Granularity): string {
  if (granularity === 'month') return monthShort.format(utc(start)).replace('.', '')
  return formatDate(start).slice(0, 5)                 // dd/mm
}

function longLabel(start: string, granularity: Granularity): string {
  if (granularity === 'month') return monthLong.format(utc(start))
  if (granularity === 'week') return `Semana del ${formatDate(start)}`
  return formatDate(start)
}

function compactAmount(value: number): string {
  return compact.format(value)
}

function prefersReducedMotion(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}
