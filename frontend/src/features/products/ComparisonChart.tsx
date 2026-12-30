/**
 * Las ventas netas de varios productos o categorías, una línea por cada uno (D54).
 *
 * Como el gráfico del panel: los colores salen de los tokens mediante clases
 * (Products.css), con leyenda en texto, y debajo una tabla con los mismos datos
 * formateados desde el texto exacto de la API.
 */

import { useId } from 'react'
import {
  CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount } from '../../format'
import { ChartNotes } from '../notes/ChartNotes'
import type { NoteGroup } from '../notes/groups'
import { noteMarks } from '../notes/marks'
import { TooltipNotes } from '../notes/TooltipNotes'
import { useChartNotes } from '../notes/useChartNotes'
import { useChartFrame } from '../panel/chartFrame'
import { compactAmount, longLabel, shortLabel } from '../panel/chartLabels'
import { GRANULARITIES, isPartial, type Granularity, type Period } from '../panel/period'
import { t } from '../../i18n'

export type ComparedSeries = {
  key: string
  /** Su color, de 1 a 5: no cambia aunque se quiten otras series. */
  slot: number
  label: string
  points: { period_start: string, net_sales: string }[]
}

type Props = {
  currency: string
  title: string
  series: ComparedSeries[]
  period: Period
  /** La de los datos que se ven; al cambiarla, la elegida va por delante hasta que llegan. */
  granularity: Granularity
  chosenGranularity: Granularity
  onGranularity: (granularity: Granularity) => void
  loading: boolean
  error: Error | null
}

type Datum = { start: string, partial: boolean, amounts: string[], values: number[] }

// Con pocos puntos se marca cada uno; con muchos, los círculos taparían las líneas.
const MAX_DOTS = 31

export function ComparisonChart({
  currency, title, series, period, granularity, chosenGranularity, onGranularity, loading, error,
}: Props) {
  const titleId = useId()
  const frame = useChartFrame()
  const data: Datum[] = (series[0]?.points ?? []).map((point, i) => ({
    start: point.period_start,
    partial: isPartial(point.period_start, granularity, period),
    amounts: series.map((s) => s.points[i].net_sales),
    values: series.map((s) => Number(s.points[i].net_sales)),
  }))
  const notes = useChartNotes(data.map((d) => d.start), granularity, period)

  return (
    <section className="card chart-card" aria-labelledby={titleId} aria-busy={loading}>
      <div className="chart-head">
        <h3 id={titleId}>{title}</h3>
        <div className="segmented" role="group" aria-label={t('Agrupar por')}>
          {GRANULARITIES.map(({ id, label }) => (
            <button key={id} type="button" className="segmented-item"
                    aria-pressed={chosenGranularity === id} onClick={() => onGranularity(id)}>
              {label}
            </button>
          ))}
        </div>
      </div>

      <ErrorMessage error={error} />
      {loading && data.length === 0 && <Loading shape="chart" />}
      {data.length > 0 && (
        <>
          <ul className="series-legend" aria-label={t('Leyenda')}>
            {series.map((s) => (
              <li key={s.key} className="series-name">
                <span className={`swatch series-${s.slot}`} aria-hidden="true" /> {s.label}
              </li>
            ))}
          </ul>
          <div className="chart" aria-hidden="true">
            <ResponsiveContainer {...frame.container}>
              <LineChart data={data} margin={{ ...frame.margin, right: 12 }}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="start" tickFormatter={(start: string) => shortLabel(start, granularity)}
                       {...frame.x}
                       padding={{ left: 12, right: 12 }} />
                <YAxis tickFormatter={compactAmount} {...frame.y} />
                <ReferenceLine y={0} className="chart-zero" />
                {noteMarks(notes.groups, false)}
                <Tooltip isAnimationActive={false}
                         content={({ active, payload }) => (
                           <ChartTooltip active={active} datum={payload?.[0]?.payload as Datum | undefined}
                                         series={series} granularity={granularity} currency={currency}
                                         notes={notes.groups} />
                         )} />
                {series.map((s, i) => (
                  <Line key={s.key} dataKey={(d: Datum) => d.values[i]} name={s.label} type="linear"
                        className={`series-line series-${s.slot}`} strokeWidth={2} isAnimationActive={false}
                        dot={data.length <= MAX_DOTS && { r: 4, className: `series-${s.slot}` }}
                        activeDot={{ r: 5, className: `series-${s.slot}` }} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
          {data.some((d) => d.partial) && (
            <p className="muted small">
              {t('Hay periodos incompletos: el periodo elegido solo cubre una parte de esa semana o ese mes. Están señalados en la tabla.')}
            </p>
          )}
          <ChartNotes data={notes} />
          <details className="chart-table">
            <summary>{t('Ver los datos en una tabla')}</summary>
            <div className="table-wrap">
              <table className="table">
                <caption className="visually-hidden">{t('{title} por periodo, en {currency}', { title, currency })}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('Periodo')}</th>
                    {series.map((s) => <th key={s.key} scope="col" className="num">{s.label}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {data.map((d) => (
                    <tr key={d.start}>
                      <td>{longLabel(d.start, granularity)}{d.partial && ` ${t('(incompleto)')}`}</td>
                      {series.map((s, i) => <td key={s.key} className="num">{formatAmount(d.amounts[i])}</td>)}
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

function ChartTooltip({ active, datum, series, granularity, currency, notes }: {
  active?: boolean, datum?: Datum, series: ComparedSeries[], granularity: Granularity, currency: string,
  notes: NoteGroup[],
}) {
  if (!active || !datum) return null
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{longLabel(datum.start, granularity)}</p>
      {series.map((s, i) => (
        <p key={s.key} className="series-tooltip">
          <span className={`swatch series-${s.slot}`} />
          <span>{s.label}</span>
          <span className="chart-tooltip-value">{formatAmount(datum.amounts[i], currency)}</span>
        </p>
      ))}
      {datum.partial && <p className="chart-tooltip-note">{t('Incompleto: solo cuenta la parte del periodo elegido.')}</p>}
      <TooltipNotes groups={notes} start={datum.start} granularity={granularity} />
    </div>
  )
}
