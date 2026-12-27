/** El dibujo de la estimación: lo real en continuo y lo estimado en discontinuo, con su margen. */

import {
  Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { CurrencyForecast } from '../../api/types'
import { formatAmount } from '../../format'
import { useChartFrame } from '../panel/chartFrame'
import { compactAmount, longLabel, shortLabel } from '../panel/chartLabels'
import { t } from '../../i18n'

type Datum = {
  start: string, real?: number, estimate?: number, range?: [number, number], text: string,
}

export function ForecastChart({ item }: { item: CurrencyForecast }) {
  const frame = useChartFrame()
  const { currency, history, months } = item
  const data: Datum[] = history.map((p, i) => ({
    start: p.month,
    real: Number(p.net_sales),
    // La discontinua arranca en el último mes real, para que no quede suelta.
    estimate: i === history.length - 1 ? Number(p.net_sales) : undefined,
    text: t('Real: {amount}', { amount: formatAmount(p.net_sales, currency) }),
  }))
  for (const m of months) {
    data.push({
      start: m.month,
      estimate: Number(m.estimate),
      range: [Number(m.low), Number(m.high)],
      text: t('Estimación: {estimate} (entre {low} y {high})', {
        estimate: formatAmount(m.estimate, currency), low: formatAmount(m.low, currency),
        high: formatAmount(m.high, currency),
      }),
    })
  }
  return (
    <div className="chart" aria-hidden="true">
      <ResponsiveContainer {...frame.container}>
        <ComposedChart data={data} margin={frame.margin}>
          <CartesianGrid vertical={false} />
          <XAxis dataKey="start" tickFormatter={(s: string) => shortLabel(s, 'month')} {...frame.x} />
          <YAxis tickFormatter={compactAmount} {...frame.y} />
          <Tooltip isAnimationActive={false} content={({ active, payload }) => {
            const datum = payload?.[0]?.payload as Datum | undefined
            if (!active || !datum) return null
            return (
              <div className="chart-tooltip">
                <p className="chart-tooltip-label">{longLabel(datum.start, 'month')}</p>
                <p className="chart-tooltip-note">{datum.text}</p>
              </div>
            )
          }} />
          <Area dataKey="range" className="forecast-range" isAnimationActive={false} />
          <Line dataKey="real" className="forecast-real" dot={false} isAnimationActive={false} />
          <Line dataKey="estimate" className="forecast-estimate" strokeDasharray="6 4"
                dot={false} isAnimationActive={false} />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  )
}
