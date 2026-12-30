/** El gráfico de un informe agrupado por tiempo: su primera cifra, periodo a periodo (T30). */

import { useId } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { CurrencyReport } from '../../api/types'
import { formatDate } from '../../format'
import { BAR, useChartFrame } from '../panel/chartFrame'
import { compactAmount } from '../panel/chartLabels'
import { figureText } from './cells'
import { t } from '../../i18n'

type Chart = NonNullable<CurrencyReport['chart']>

/** «03/26», «T1 26», «2026» o el día: corto, para el eje. */
function tick(group: string, start: string): string {
  const [year, month] = start.split('-')
  if (group === 'year') return year
  if (group === 'quarter') return t('T{quarter} {year}', { quarter: Math.ceil(Number(month) / 3), year: year.slice(2) })
  if (group === 'month') return `${month}/${year.slice(2)}`
  return formatDate(start).slice(0, 5)
}

/** El último día de la semana, el mes, el trimestre o el año que empieza ese día. */
export function lastDayOf(group: string, start: string): string {
  const end = new Date(`${start}T00:00:00Z`)
  if (group === 'week') end.setUTCDate(end.getUTCDate() + 6)
  const months = { month: 1, quarter: 3, year: 12 }[group]
  // El día 0 del mes siguiente es el último de este.
  if (months) end.setUTCMonth(end.getUTCMonth() + months, 0)
  return end.toISOString().slice(0, 10)
}

export function ReportChart({ chart, group, label, kind, currency, days }: {
  chart: Chart, group: string, label: string, kind: string, currency: string,
  /** Los días de los que hay datos: un mes a medias no puede parecer una caída. */
  days: { from: string, to: string },
}) {
  const titleId = useId()
  const frame = useChartFrame()
  const title = kind === 'amount' ? t('{label} en {currency}', { label, currency }) : label
  const data = chart.points.map((p) => ({
    start: p.start, value: p.value === null ? null : Number(p.value), text: figureText(kind, p.value),
    partial: p.start < days.from || lastDayOf(group, p.start) > days.to,
  }))
  return (
    <section className="card chart-card reports-chart" aria-labelledby={titleId}>
      <h4 id={titleId}>{title}</h4>
      <div className="chart" aria-hidden="true">
        <ResponsiveContainer {...frame.container}>
          <BarChart data={data} margin={frame.margin} barCategoryGap="18%">
            <CartesianGrid vertical={false} />
            <XAxis dataKey="start" tickFormatter={(start: string) => tick(group, start)} {...frame.x} />
            <YAxis tickFormatter={compactAmount} {...frame.y} />
            <Tooltip isAnimationActive={false} content={({ active, payload }) => {
              const datum = payload?.[0]?.payload as (typeof data)[number] | undefined
              return active && datum ? (
                <div className="chart-tooltip">
                  <p className="chart-tooltip-label">{tick(group, datum.start)}{datum.partial && ` ${t('(incompleto)')}`}</p>
                  <p className="chart-tooltip-value">{datum.text}</p>
                </div>
              ) : null
            }} />
            <Bar dataKey="value" {...BAR} isAnimationActive={false}>
              {data.map((d) => <Cell key={d.start} className={d.partial ? 'bar bar-partial' : 'bar'} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      {data.some((d) => d.partial) && (
        <p className="muted small chart-note">
          <span className="swatch swatch-partial" aria-hidden="true" />{' '}
          {t('Las columnas más claras son periodos incompletos: solo hay datos de una parte de sus días.')}
        </p>
      )}
      <p className="muted small">{t('Las mismas cifras están en la tabla de abajo.')}</p>
    </section>
  )
}
