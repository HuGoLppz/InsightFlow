/**
 * Devoluciones y anulaciones por día, semana o mes (D78), en columnas apiladas, y debajo una
 * tabla con todas las cifras de cada periodo. Se carga aparte (lazy), con Recharts.
 */

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ReturnsEvolution, ReturnsPoint } from '../../api/types'
import { formatAmount, formatPercent } from '../../format'
import { ChartNotes } from '../notes/ChartNotes'
import type { NoteGroup } from '../notes/groups'
import { noteMarks } from '../notes/marks'
import { TooltipNotes } from '../notes/TooltipNotes'
import { useChartNotes } from '../notes/useChartNotes'
import { BAR, useChartFrame } from '../panel/chartFrame'
import { compactAmount, longLabel, shortLabel } from '../panel/chartLabels'
import { isPartial, type Granularity, type Period } from '../panel/period'
import { t } from '../../i18n'

/** `Number()` solo para dibujar: las cifras se escriben desde el texto de `point`. */
type Datum = { start: string, returned: number, cancelled: number, partial: boolean, point: ReturnsPoint }

export function ReturnsChart({ evolution, period, granularity }: {
  evolution: ReturnsEvolution, period: Period, granularity: Granularity,
}) {
  const { currency } = evolution
  const frame = useChartFrame()
  const data: Datum[] = evolution.points.map((point) => ({
    start: point.period_start, returned: Number(point.returned), cancelled: Number(point.cancelled),
    partial: isPartial(point.period_start, granularity, period), point,
  }))
  const nothing = data.every((d) => d.returned === 0 && d.cancelled === 0)
  const notes = useChartNotes(data.map((d) => d.start), granularity, period)

  return (
    <>
      {nothing && <p className="notice">{t('No hay devoluciones ni anulaciones en este periodo.')}</p>}
      {!nothing && (
        <>
          <div className="chart" aria-hidden="true">
            <ResponsiveContainer {...frame.container}>
              <BarChart data={data} margin={frame.margin} barCategoryGap="18%">
                <CartesianGrid vertical={false} />
                <XAxis dataKey="start" tickFormatter={(start: string) => shortLabel(start, granularity)}
                       {...frame.x} />
                <YAxis tickFormatter={compactAmount} {...frame.y} />
                {noteMarks(notes.groups)}
                <Tooltip isAnimationActive={false}
                         content={({ active, payload }) => (
                           <ChartTooltip active={active} datum={payload?.[0]?.payload as Datum | undefined}
                                         granularity={granularity} currency={currency} notes={notes.groups} />
                         )} />
                <Bar dataKey="returned" stackId="undone" className="bar-returned" maxBarSize={BAR.maxBarSize}
                     isAnimationActive={false}>
                  {data.map((d) => <Cell key={d.start} className={d.partial ? 'bar-partial' : undefined} />)}
                </Bar>
                <Bar dataKey="cancelled" stackId="undone" className="bar-cancelled" {...BAR}
                     isAnimationActive={false}>
                  {data.map((d) => <Cell key={d.start} className={d.partial ? 'bar-partial' : undefined} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="muted small chart-legend">
            <span><span className="swatch swatch-returned" aria-hidden="true" /> {t('Devoluciones')}</span>
            <span><span className="swatch swatch-cancelled" aria-hidden="true" /> {t('Anulaciones')}</span>
          </p>
          {data.some((d) => d.partial) && (
            <p className="muted small chart-note">
              <span className="swatch swatch-partial" aria-hidden="true" />{' '}
              {t('Las columnas más claras son periodos incompletos: el periodo elegido solo cubre una parte de esa semana o ese mes.')}
            </p>
          )}
        </>
      )}
      <ChartNotes data={notes} />
      <details className="chart-table">
        <summary>{t('Ver los datos en una tabla')}</summary>
        <div className="table-wrap">
          <table className="table table-records">
            <caption>{t('Devoluciones, anulaciones y descuentos por periodo, en {currency}', { currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Periodo')}</th>
                <th scope="col" className="num">{t('Vendido')}</th>
                <th scope="col" className="num">{t('Devoluciones')}</th>
                <th scope="col" className="num">{t('Anulaciones')}</th>
                <th scope="col" className="num">{t('Tasa')}</th>
                <th scope="col" className="num">{t('Descuentos')}</th>
              </tr>
            </thead>
            <tbody>
              {data.map(({ start, partial, point }) => (
                <tr key={start}>
                  <td className="cell-title">{longLabel(start, granularity)}{partial && ` ${t('(incompleto)')}`}</td>
                  <td className="num" data-label={t('Vendido')}>{formatAmount(point.sales)}</td>
                  <td className="num" data-label={t('Devoluciones')}>{formatAmount(point.returned)}</td>
                  <td className="num" data-label={t('Anulaciones')}>{formatAmount(point.cancelled)}</td>
                  <td className="num" data-label={t('Tasa')}>{point.rate_pct === null ? '—' : formatPercent(point.rate_pct)}</td>
                  <td className="num" data-label={t('Descuentos')}>{formatAmount(point.discounts)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}

function ChartTooltip({ active, datum, granularity, currency, notes }: {
  active?: boolean, datum?: Datum, granularity: Granularity, currency: string, notes: NoteGroup[],
}) {
  if (!active || !datum) return null
  const { point } = datum
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{longLabel(datum.start, granularity)}</p>
      <p className="chart-tooltip-value">{t('{amount} devueltos', { amount: formatAmount(point.returned, currency) })}</p>
      <p className="chart-tooltip-value">{t('{amount} anulados', { amount: formatAmount(point.cancelled, currency) })}</p>
      {point.rate_pct !== null && <p className="chart-tooltip-note">{t('Tasa: {percent}', { percent: formatPercent(point.rate_pct) })}</p>}
      {datum.partial && <p className="chart-tooltip-note">{t('Incompleto: solo cuenta la parte del periodo elegido.')}</p>}
      <TooltipNotes groups={notes} start={datum.start} granularity={granularity} />
    </div>
  )
}
