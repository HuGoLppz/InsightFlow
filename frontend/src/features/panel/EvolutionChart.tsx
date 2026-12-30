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
import type { EvolutionSeries, MarginFigures } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatPercent } from '../../format'
import { ChartNotes } from '../notes/ChartNotes'
import type { NoteGroup } from '../notes/groups'
import { noteMarks } from '../notes/marks'
import { TooltipNotes } from '../notes/TooltipNotes'
import { useChartNotes } from '../notes/useChartNotes'
import { BAR, useChartFrame } from './chartFrame'
import { compactAmount, longLabel, shortLabel } from './chartLabels'
import { GRANULARITIES, isPartial, type Granularity, type Period } from './period'
import { t } from '../../i18n'

type Props = {
  currency: string
  /** Por defecto, «Evolución de las ventas netas»; un país o un producto lo nombran. */
  title?: string
  series: Pick<EvolutionSeries, 'points'> | undefined
  period: Period
  /** La de los datos que se ven; al cambiarla, la elegida va por delante hasta que llegan. */
  granularity: Granularity
  /** La que marca el selector; sin ella, la de los datos. */
  chosenGranularity?: Granularity
  onGranularity: (granularity: Granularity) => void
  definition: string | undefined
  loading: boolean
  error: Error | null
}

/** `margin`: null si la empresa no tiene costes (D79). */
type Datum = { start: string, value: number, amount: string, partial: boolean, margin: MarginFigures | null }

export function EvolutionChart({
  currency, title = t('Evolución de las ventas netas'), series, period, granularity,
  chosenGranularity = granularity, onGranularity, definition, loading, error,
}: Props) {
  const titleId = useId()
  const frame = useChartFrame()
  const data: Datum[] = (series?.points ?? []).map((point) => ({
    start: point.period_start,
    value: Number(point.net_sales),
    amount: point.net_sales,
    partial: isPartial(point.period_start, granularity, period),
    margin: ('margin' in point ? point.margin as MarginFigures | null : null) ?? null,
  }))
  const anyMargin = data.some((d) => d.margin)
  const anyPartial = data.some((d) => d.partial)
  const notes = useChartNotes(data.map((d) => d.start), granularity, period)

  return (
    <section className="card chart-card" aria-labelledby={titleId}>
      <div className="chart-head">
        <div>
          <h3 id={titleId}>{title}</h3>
          {definition && <p className="muted small">{definition}</p>}
        </div>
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
      {loading && !series && <Loading shape="chart" />}
      {!loading && !error && data.length === 0 && (
        <p className="notice">{t('No hay ventas en {currency} en este periodo.', { currency })}</p>
      )}

      {data.length > 0 && (
        <>
          <div className="chart" aria-hidden="true">
            <ResponsiveContainer {...frame.container}>
              <BarChart data={data} margin={frame.margin} barCategoryGap="18%">
                <CartesianGrid vertical={false} />
                <XAxis dataKey="start" tickFormatter={(start: string) => shortLabel(start, granularity)}
                       {...frame.x} />
                <YAxis tickFormatter={compactAmount} {...frame.y} />
                <ReferenceLine y={0} className="chart-zero" />
                {noteMarks(notes.groups)}
                <Tooltip isAnimationActive={false}
                         content={({ active, payload }) => (
                           <ChartTooltip active={active} datum={payload?.[0]?.payload as Datum | undefined}
                                         granularity={granularity} currency={currency} notes={notes.groups} />
                         )} />
                <Bar dataKey="value" {...BAR} isAnimationActive={!prefersReducedMotion()}>
                  {data.map((d) => <Cell key={d.start} className={d.partial ? 'bar bar-partial' : 'bar'} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          {anyPartial && (
            <p className="muted small chart-note">
              <span className="swatch swatch-partial" aria-hidden="true" />{' '}
              {t('Las columnas más claras son periodos incompletos: el periodo elegido solo cubre una parte de esa semana o ese mes.')}
            </p>
          )}
          <ChartNotes data={notes} />
          <details className="chart-table">
            <summary>{t('Ver los datos en una tabla')}</summary>
            <div className="table-wrap">
              <table className="table">
                <caption className="visually-hidden">{t('Ventas netas por periodo, en {currency}', { currency })}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('Periodo')}</th>
                    <th scope="col" className="num">{t('Ventas netas')}</th>
                    {anyMargin && <th scope="col" className="num">{t('Margen')}</th>}
                    {anyMargin && <th scope="col" className="num">{t('Ventas con coste')}</th>}
                  </tr>
                </thead>
                <tbody>
                  {data.map((d) => (
                    <tr key={d.start}>
                      <td>{longLabel(d.start, granularity)}{d.partial && ` ${t('(incompleto)')}`}</td>
                      <td className="num">{formatAmount(d.amount, currency)}</td>
                      {anyMargin && (
                        <td className="num">
                          {d.margin?.margin ? formatAmount(d.margin.margin, currency) : '—'}
                        </td>
                      )}
                      {anyMargin && (
                        <td className="num">
                          {d.margin?.coverage_pct ? formatPercent(d.margin.coverage_pct) : '—'}
                        </td>
                      )}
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

function ChartTooltip({ active, datum, granularity, currency, notes }: {
  active?: boolean, datum?: Datum, granularity: Granularity, currency: string, notes: NoteGroup[],
}) {
  if (!active || !datum) return null
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{longLabel(datum.start, granularity)}</p>
      <p className="chart-tooltip-value">{formatAmount(datum.amount, currency)}</p>
      {datum.margin?.margin && (
        <p className="chart-tooltip-note">{t('Margen: {amount}', { amount: formatAmount(datum.margin.margin, currency) })}</p>
      )}
      {datum.partial && <p className="chart-tooltip-note">{t('Incompleto: solo cuenta la parte del periodo elegido.')}</p>}
      <TooltipNotes groups={notes} start={datum.start} granularity={granularity} />
    </div>
  )
}

function prefersReducedMotion(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}
