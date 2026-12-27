/**
 * Clientes nuevos y recurrentes por día, semana o mes (D37), en columnas apiladas.
 *
 * Como el gráfico del panel: los colores salen de los tokens mediante clases
 * (Customers.css), con leyenda en texto, y debajo una tabla con los mismos datos.
 * Se carga aparte (lazy), con Recharts.
 */

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { NewReturningEvolution } from '../../api/types'
import { formatInteger } from '../../format'
import { ChartNotes } from '../notes/ChartNotes'
import type { NoteGroup } from '../notes/groups'
import { noteMarks } from '../notes/marks'
import { TooltipNotes } from '../notes/TooltipNotes'
import { useChartNotes } from '../notes/useChartNotes'
import { BAR, useChartFrame } from '../panel/chartFrame'
import { longLabel, shortLabel } from '../panel/chartLabels'
import { isPartial, type Granularity, type Period } from '../panel/period'
import { t, tn } from '../../i18n'

type Datum = { start: string, new: number, returning: number, partial: boolean }

export function NewReturningChart({ evolution, period }: {
  evolution: NewReturningEvolution, period: Period,
}) {
  const frame = useChartFrame()
  // La de estos datos, no la elegida: al cambiarla, los anteriores se ven hasta que llegan los nuevos.
  const granularity = evolution.granularity as Granularity
  const data: Datum[] = evolution.points.map((p) => ({
    start: p.period_start, new: p.new_customers, returning: p.returning_customers,
    partial: isPartial(p.period_start, granularity, period),
  }))
  const notes = useChartNotes(data.map((d) => d.start), granularity, period)

  return (
    <>
      <div className="chart" aria-hidden="true">
        <ResponsiveContainer {...frame.container}>
          <BarChart data={data} margin={frame.margin} barCategoryGap="18%">
            <CartesianGrid vertical={false} />
            <XAxis dataKey="start" tickFormatter={(start: string) => shortLabel(start, granularity)}
                   {...frame.x} />
            <YAxis allowDecimals={false} {...frame.y} width={44} />
            {noteMarks(notes.groups)}
            <Tooltip isAnimationActive={false}
                     content={({ active, payload }) => (
                       <ChartTooltip active={active} datum={payload?.[0]?.payload as Datum | undefined}
                                     granularity={granularity} notes={notes.groups} />
                     )} />
            <Bar dataKey="returning" stackId="customers" className="bar-returning" maxBarSize={BAR.maxBarSize}
                 isAnimationActive={false} />
            <Bar dataKey="new" stackId="customers" className="bar-new" {...BAR}
                 isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="muted small chart-legend">
        <span><span className="swatch swatch-new" aria-hidden="true" /> {t('Nuevos')}</span>
        <span><span className="swatch swatch-returning" aria-hidden="true" /> {t('Recurrentes')}</span>
      </p>
      <ChartNotes data={notes} />
      <details className="chart-table">
        <summary>{t('Ver los datos en una tabla')}</summary>
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">{t('Clientes nuevos y recurrentes por periodo, en {currency}', { currency: evolution.currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Periodo')}</th>
                <th scope="col" className="num">{t('Nuevos')}</th>
                <th scope="col" className="num">{t('Recurrentes')}</th>
              </tr>
            </thead>
            <tbody>
              {data.map((d) => (
                <tr key={d.start}>
                  <td>{longLabel(d.start, granularity)}{d.partial && ` ${t('(incompleto)')}`}</td>
                  <td className="num">{formatInteger(d.new)}</td>
                  <td className="num">{formatInteger(d.returning)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}

function ChartTooltip({ active, datum, granularity, notes }: {
  active?: boolean, datum?: Datum, granularity: Granularity, notes: NoteGroup[],
}) {
  if (!active || !datum) return null
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{longLabel(datum.start, granularity)}</p>
      <p className="chart-tooltip-value">{tn('{n} nuevos', '{n} nuevos', { n: datum.new })}</p>
      <p className="chart-tooltip-value">{tn('{n} recurrentes', '{n} recurrentes', { n: datum.returning })}</p>
      {datum.partial && <p className="chart-tooltip-note">{t('Incompleto: solo cuenta la parte del periodo elegido.')}</p>}
      <TooltipNotes groups={notes} start={datum.start} granularity={granularity} />
    </div>
  )
}
