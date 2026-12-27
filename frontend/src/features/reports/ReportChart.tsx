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

export function ReportChart({ chart, group, label, kind, currency }: {
  chart: Chart, group: string, label: string, kind: string, currency: string,
}) {
  const titleId = useId()
  const frame = useChartFrame()
  const title = kind === 'amount' ? t('{label} en {currency}', { label, currency }) : label
  const data = chart.points.map((p) => ({
    start: p.start, value: p.value === null ? null : Number(p.value), text: figureText(kind, p.value),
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
              const datum = payload?.[0]?.payload as { start: string, text: string } | undefined
              return active && datum ? (
                <div className="chart-tooltip">
                  <p className="chart-tooltip-label">{tick(group, datum.start)}</p>
                  <p className="chart-tooltip-value">{datum.text}</p>
                </div>
              ) : null
            }} />
            <Bar dataKey="value" {...BAR} isAnimationActive={false}>
              {data.map((d) => <Cell key={d.start} className="bar" />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="muted small">{t('Las mismas cifras están en la tabla de abajo.')}</p>
    </section>
  )
}
