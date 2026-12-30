/**
 * Las ventas sumadas día a día, frente al otro periodo y al objetivo (D131). Entre las dos líneas,
 * cálido donde se va por encima y frío donde se va por debajo. Las cifras son de la API: `Number()`
 * solo dibuja. La tabla de debajo da los mismos datos.
 */

import { useId } from 'react'
import {
  Area, CartesianGrid, ComposedChart, Line, ReferenceDot, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { CurrencyPace, Pace } from '../../api/types'
import { useScreen } from '../../components/useScreen'
import { formatAmount, formatDate, formatMoney } from '../../format'
import { t } from '../../i18n'
import type { Compared } from '../filters/useComparison'
import { useChartFrame } from '../panel/chartFrame'
import { compactAmount } from '../panel/chartLabels'
import { axisTicks, toDraw, type Datum, type Point } from './paceData'

// En el propio rótulo y no en la hoja de estilos: Recharts escribe su color en línea.
const LABEL = { fill: 'var(--ink)', fontSize: 15, fontWeight: 650 }
const LABEL_BEFORE = { fill: 'var(--ink-2)', fontSize: 15 }

/** Los días que se rotulan: el primero, el 10, el 20 y el último de un mes; si no, cuatro repartidos. */
function ticksOf(points: Point[], month: boolean): number[] {
  const end = points.length - 1
  if (month && end >= 27) return [0, 9, 19, end]
  return [...new Set([0, Math.round(end / 3), Math.round(end * 2 / 3), end])]
}

export function PaceChart({ block, pace, comparison, than }: {
  block: CurrencyPace, pace: Pace, comparison: Compared,
  /** «que en 2025»: con qué se compara, detrás de «más» o «menos». */
  than: string | null,
}) {
  const id = useId()
  const phone = useScreen() === 'phone'
  const frame = useChartFrame()
  const { currency, points, difference, since, target } = block
  const data = toDraw(points)
  const last = data.findLast(({ now }) => now !== null)
  const levels = axisTicks([Number(target ?? 0), ...data.flatMap(({ now, before }) => [now ?? 0, before ?? 0])])
  const comparing = than !== null && points.some(({ previous }) => previous !== null)
  const yearly = comparison === 'year'
  const yearOf = (day: string | null) => (day ?? '').slice(0, 4)
  // Doce meses caen en dos años: «2025» sería mentira para una de las dos mitades.
  const oneYear = yearly && yearOf(points[0].day) === yearOf(points.at(-1)!.day)
  const nowName = oneYear && comparing ? yearOf(points[0].day) : t('Ahora')
  const beforeName = oneYear ? yearOf(points[0].previous_day) : yearly ? t('Un año antes') : t('Antes')

  const title = !pace.whole_month ? t('Las ventas, sumadas día a día')
    : comparing && yearly ? target ? t('El mes, frente al año anterior y al objetivo') : t('El mes, frente al año anterior')
      : target ? t('El mes, frente al objetivo') : t('El mes, día a día')
  const sub = !comparing || difference === null || !last ? null
    : saying(difference, currency, than, since && since > points[0].day ? formatDate(since).slice(0, 5) : null)

  return (
    <section aria-labelledby={id} className="today-part">
      <h3 id={id}>{title}</h3>
      {sub && <p className="today-sub">{sub}</p>}
      <div className="chart pace-chart" aria-hidden="true">
        <ResponsiveContainer {...frame.container} height={phone ? 240 : 320}>
          <ComposedChart data={data} margin={{ top: 26, right: phone || !comparing ? 8 : 48, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="x" type="number" domain={[0, points.length - 1]} ticks={ticksOf(points, pace.whole_month)}
                   tickFormatter={(x: number) => pace.whole_month
                     ? String(Number(points[x].day.slice(8))) : formatDate(points[x].day).slice(0, 5)}
                   {...frame.x} interval={0} />
            <YAxis tickFormatter={compactAmount} {...frame.y}
                   ticks={levels} interval={0} domain={[levels[0], levels.at(-1)!]} />
            <Tooltip isAnimationActive={false}
                     content={({ active, payload }) => active && payload?.[0]
                       ? <PaceTooltip point={(payload[0].payload as Datum).point} currency={currency}
                                      nowName={nowName} beforeName={beforeName} /> : null} />
            <Area dataKey="above" className="pace-above" stroke="none" isAnimationActive={false} activeDot={false} />
            <Area dataKey="below" className="pace-below" stroke="none" isAnimationActive={false} activeDot={false} />
            {target && (
              <ReferenceLine y={Number(target)} className="pace-target"
                             label={{ value: t('Objetivo, {amount}', { amount: formatMoney(target, currency) }),
                                      position: 'insideBottomLeft', offset: 6, ...LABEL }} />
            )}
            {comparing && <Line dataKey="before" className="pace-before" dot={false} activeDot={false} isAnimationActive={false} />}
            <Line dataKey="now" className="pace-now" dot={false} activeDot={false} isAnimationActive={false} />
            {comparing && data.at(-1)!.before !== null && (
              <ReferenceDot x={points.length - 1} y={data.at(-1)!.before!} r={0}
                            label={{ value: beforeName, ...(phone ? { position: 'left', offset: 0, dy: 24 } : { position: 'right', offset: 8 }), ...LABEL_BEFORE }} />
            )}
            {last && (
              <ReferenceDot x={last.x} y={last.now!} r={6} className="pace-end"
                            label={{ value: `${nowName}: ${formatMoney(last.point.net_sales!, currency)}`,
                                     position: last.x > points.length / 3 ? 'left' : 'right', offset: 12, dy: -14, ...LABEL }} />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <details className="chart-table">
        <summary>{t('Ver los datos en una tabla')}</summary>
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">{t('Ventas netas sumadas día a día, en {currency}', { currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Hasta el día')}</th>
                <th scope="col" className="num">{nowName}</th>
                {comparing && <th scope="col" className="num">{beforeName}</th>}
              </tr>
            </thead>
            <tbody>
              {points.map((point) => (
                <tr key={point.day}>
                  <th scope="row">{formatDate(point.day)}</th>
                  <td className="num">{point.net_sales === null ? '—' : formatAmount(point.net_sales, currency)}</td>
                  {comparing && <td className="num">{point.previous === null ? '—' : formatAmount(point.previous, currency)}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <details className="kpi-definition">
        <summary>{t('¿Cómo se calcula?')}</summary>
        <p>{pace.definitions.pace}</p>
      </details>
    </section>
  )
}

/** «Desde el 03/12, por encima: 20.186 € más que en 2025». */
function saying(difference: string, currency: string, than: string, since: string | null): string {
  const amount = formatMoney(difference.replace('-', ''), currency)
  const ahead = Math.round(Number(difference))
  if (ahead === 0) return t('Lo mismo {than}.', { than })
  if (since === null) {
    return ahead > 0 ? t('{amount} más {than}.', { amount, than }) : t('{amount} menos {than}.', { amount, than })
  }
  return ahead > 0 ? t('Desde el {since}, por encima: {amount} más {than}.', { since, amount, than })
    : t('Desde el {since}, por debajo: {amount} menos {than}.', { since, amount, than })
}

function PaceTooltip({ point, currency, nowName, beforeName }: {
  point: Point, currency: string, nowName: string, beforeName: string,
}) {
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{t('Hasta el {date}', { date: formatDate(point.day) })}</p>
      {point.net_sales !== null && <p className="chart-tooltip-value">{nowName}: {formatAmount(point.net_sales, currency)}</p>}
      {point.previous !== null && <p className="chart-tooltip-note">{beforeName}: {formatAmount(point.previous, currency)}</p>}
    </div>
  )
}
