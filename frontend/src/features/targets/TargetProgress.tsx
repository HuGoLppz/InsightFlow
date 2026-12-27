/** Cuánto se lleva de cada objetivo: el texto y una barra. Las cifras llegan de la API. */

import type { TargetProgressItem } from '../../api/types'
import { formatAmount, formatPercent } from '../../format'

export function TargetProgress({ items }: { items: TargetProgressItem[] }) {
  return (
    <ul className="target-list">
      {items.map((item) => (
        <li key={item.currency}>
          <p>
            <strong className="target-sold">{formatAmount(item.net_sales, item.currency)}</strong>
            {' '}de {formatAmount(item.target, item.currency)}
          </p>
          {/* Solo dibuja: la barra se llena al llegar, y lo dice el texto de debajo. */}
          <progress max={100} value={Math.min(Math.max(Number(item.percent), 0), 100)}
                    aria-label={`Objetivo en ${item.currency}`} />
          <p className="small">
            {formatPercent(item.percent)} del objetivo.{' '}
            {Number(item.remaining) > 0
              ? `Faltan ${formatAmount(item.remaining, item.currency)}.`
              : Number(item.excess) > 0
                ? `Objetivo superado en ${formatAmount(item.excess, item.currency)}.`
                : 'Objetivo alcanzado.'}
          </p>
        </li>
      ))}
    </ul>
  )
}
