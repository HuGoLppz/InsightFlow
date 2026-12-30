/**
 * Las ventas de los últimos meses en barras. Es un SVG propio y no el gráfico del panel: tiene
 * que salir igual en pantalla y en papel, y aquel se mide según la ventana. Sus cifras están
 * en la tabla de al lado.
 */

import { perLanguage, t } from '../../i18n'

const short = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'short', timeZone: 'UTC' }))

const WIDTH = 360
const HEIGHT = 180
const BASE = 156

export function EvolutionBars({ currency, points, partial }: {
  currency: string, points: { period_start: string, net_sales: string }[],
  /** Si los datos solo cubren una parte de ese mes. */
  partial: (start: string) => boolean,
}) {
  // Solo para dibujar: un mes negativo se queda sin barra, y la tabla dice cuánto fue.
  const amounts = points.map((p) => Math.max(Number(p.net_sales), 0))
  const top = Math.max(...amounts, 1)
  const step = WIDTH / points.length
  return (
    <svg className="report-bars" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img"
         aria-label={t('Ventas netas por mes en {currency}, en barras', { currency })}>
      <line x1="0" x2={WIDTH} y1={BASE} y2={BASE} />
      {points.map((point, index) => {
        const height = (amounts[index] / top) * (BASE - 8)
        const x = index * step
        return (
          <g key={point.period_start}>
            <rect className={partial(point.period_start) ? 'partial' : undefined}
                  x={x + step * 0.18} width={step * 0.64} y={BASE - height} height={height} />
            <text x={x + step / 2} y={HEIGHT - 8} textAnchor="middle">
              {short().format(new Date(`${point.period_start}T00:00:00Z`)).replace('.', '')}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
