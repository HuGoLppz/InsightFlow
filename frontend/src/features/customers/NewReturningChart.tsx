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
import { longLabel, shortLabel } from '../panel/chartLabels'
import { isPartial, type Granularity, type Period } from '../panel/period'

type Datum = { start: string, new: number, returning: number, partial: boolean }

export function NewReturningChart({ evolution, period }: {
  evolution: NewReturningEvolution, period: Period,
}) {
  // La de estos datos, no la elegida: al cambiarla, los anteriores se ven hasta que llegan los nuevos.
  const granularity = evolution.granularity as Granularity
  const data: Datum[] = evolution.points.map((p) => ({
    start: p.period_start, new: p.new_customers, returning: p.returning_customers,
    partial: isPartial(p.period_start, granularity, period),
  }))

  return (
    <>
      <div className="chart" aria-hidden="true">
        <ResponsiveContainer width="100%" height={240} initialDimension={{ width: 800, height: 240 }}>
          <BarChart data={data} margin={{ top: 8, right: 4, bottom: 0, left: 0 }} barCategoryGap="18%">
            <CartesianGrid vertical={false} className="chart-grid" />
            <XAxis dataKey="start" tickFormatter={(start: string) => shortLabel(start, granularity)}
                   tickLine={false} axisLine={false} minTickGap={12} className="chart-axis" />
            <YAxis allowDecimals={false} tickLine={false} axisLine={false} width={48} className="chart-axis" />
            <Tooltip isAnimationActive={false}
                     content={({ active, payload }) => (
                       <ChartTooltip active={active} datum={payload?.[0]?.payload as Datum | undefined}
                                     granularity={granularity} />
                     )} />
            <Bar dataKey="returning" stackId="customers" className="bar-returning" maxBarSize={48}
                 isAnimationActive={false} />
            <Bar dataKey="new" stackId="customers" className="bar-new" radius={[3, 3, 0, 0]} maxBarSize={48}
                 isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="muted small chart-legend">
        <span><span className="swatch swatch-new" aria-hidden="true" /> Nuevos</span>
        <span><span className="swatch swatch-returning" aria-hidden="true" /> Recurrentes</span>
      </p>
      <details className="chart-table">
        <summary>Ver los datos en una tabla</summary>
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">Clientes nuevos y recurrentes por periodo, en {evolution.currency}</caption>
            <thead>
              <tr>
                <th scope="col">Periodo</th>
                <th scope="col" className="num">Nuevos</th>
                <th scope="col" className="num">Recurrentes</th>
              </tr>
            </thead>
            <tbody>
              {data.map((d) => (
                <tr key={d.start}>
                  <td>{longLabel(d.start, granularity)}{d.partial && ' (incompleto)'}</td>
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

function ChartTooltip({ active, datum, granularity }: {
  active?: boolean, datum?: Datum, granularity: Granularity,
}) {
  if (!active || !datum) return null
  return (
    <div className="chart-tooltip">
      <p className="chart-tooltip-label">{longLabel(datum.start, granularity)}</p>
      <p className="chart-tooltip-value">{formatInteger(datum.new)} nuevos</p>
      <p className="chart-tooltip-value">{formatInteger(datum.returning)} recurrentes</p>
      {datum.partial && <p className="chart-tooltip-note">Incompleto: solo cuenta la parte del periodo elegido.</p>}
    </div>
  )
}
