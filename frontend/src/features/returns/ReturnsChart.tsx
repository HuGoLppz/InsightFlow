/**
 * Devoluciones y anulaciones por día, semana o mes (D78), en columnas apiladas, y debajo una
 * tabla con todas las cifras de cada periodo. Se carga aparte (lazy), con Recharts.
 */

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ReturnsEvolution, ReturnsPoint } from '../../api/types'
import { formatAmount, formatPercent } from '../../format'
import { compactAmount, longLabel, shortLabel } from '../panel/chartLabels'
import { isPartial, type Granularity, type Period } from '../panel/period'

/** `Number()` solo para dibujar: las cifras se escriben desde el texto de `point`. */
type Datum = { start: string, returned: number, cancelled: number, partial: boolean, point: ReturnsPoint }

export function ReturnsChart({ evolution, period, granularity }: {
  evolution: ReturnsEvolution, period: Period, granularity: Granularity,
}) {
  const { currency } = evolution
  const data: Datum[] = evolution.points.map((point) => ({
    start: point.period_start, returned: Number(point.returned), cancelled: Number(point.cancelled),
    partial: isPartial(point.period_start, granularity, period), point,
  }))
  const nothing = data.every((d) => d.returned === 0 && d.cancelled === 0)

  return (
    <>
      {nothing && <p className="notice">No hay devoluciones ni anulaciones en este periodo.</p>}
      {!nothing && (
        <>
          <div className="chart" aria-hidden="true">
            <ResponsiveContainer width="100%" height={260} initialDimension={{ width: 800, height: 260 }}>
              <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barCategoryGap="18%">
                <CartesianGrid vertical={false} className="chart-grid" />
                <XAxis dataKey="start" tickFormatter={(start: string) => shortLabel(start, granularity)}
                       tickLine={false} axisLine={false} minTickGap={12} className="chart-axis" />
                <YAxis tickFormatter={compactAmount} tickLine={false} axisLine={false} width={64}
                       className="chart-axis" />
                <Tooltip isAnimationActive={false}
                         content={({ active, payload }) => (
                           <ChartTooltip active={active} datum={payload?.[0]?.payload as Datum | undefined}
                                         granularity={granularity} currency={currency} />
                         )} />
                <Bar dataKey="returned" stackId="undone" className="bar-returned" maxBarSize={48}
                     isAnimationActive={false} />
                <Bar dataKey="cancelled" stackId="undone" className="bar-cancelled" maxBarSize={48}
                     isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="muted small chart-legend">
            <span><span className="swatch swatch-returned" aria-hidden="true" /> Devoluciones</span>
            <span><span className="swatch swatch-cancelled" aria-hidden="true" /> Anulaciones</span>
          </p>
          {data.some((d) => d.partial) && (
            <p className="muted small">
              Hay periodos incompletos: el periodo elegido solo cubre una parte de esa semana o ese
              mes. Están señalados en la tabla.
            </p>
          )}
        </>
      )}
      <details className="chart-table">
        <summary>Ver los datos en una tabla</summary>
        <div className="table-wrap">
          <table className="table">
            <caption>Devoluciones, anulaciones y descuentos por periodo, en {currency}</caption>
            <thead>
              <tr>
                <th scope="col">Periodo</th>
                <th scope="col" className="num">Vendido</th>
                <th scope="col" className="num">Devoluciones</th>
                <th scope="col" className="num">Anulaciones</th>
                <th scope="col" className="num">Tasa</th>
                <th scope="col" className="num">Descuentos</th>
              </tr>
            </thead>
            <tbody>
              {data.map(({ start, partial, point }) => (
                <tr key={start}>
                  <td>{longLabel(start, granularity)}{partial && ' (incompleto)'}</td>
                  <td className="num">{formatAmount(point.sales)}</td>
                  <td className="num">{formatAmount(point.returned)}</td>
                  <td className="num">{formatAmount(point.cancelled)}</td>
                  <td className="num">{point.rate_pct === null ? '—' : formatPercent(point.rate_pct)}</td>
                  <td className="num">{formatAmount(point.discounts)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}

function ChartTooltip({ active, datum, granularity, currency }: {
  active?: boolean, datum?: Datum, granularity: Granularity, currency: string,
}) {
  if (!active || !datum) return null
  const { point } = datum
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{longLabel(datum.start, granularity)}</p>
      <p className="chart-tooltip-value">{formatAmount(point.returned, currency)} devueltos</p>
      <p className="chart-tooltip-value">{formatAmount(point.cancelled, currency)} anulados</p>
      {point.rate_pct !== null && <p className="chart-tooltip-note">Tasa: {formatPercent(point.rate_pct)}</p>}
      {datum.partial && <p className="chart-tooltip-note">Incompleto: solo cuenta la parte del periodo elegido.</p>}
    </div>
  )
}
