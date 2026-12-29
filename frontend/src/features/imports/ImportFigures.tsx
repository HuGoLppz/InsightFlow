/** Lo que trae un archivo, en tres cifras: antes de importarlo y al revisar su carga (D133). */

import { formatAmount, formatDate, formatInteger } from '../../format'
import { t, tn } from '../../i18n'
import { localDay } from '../batches/dates'

type Props = {
  /** Por moneda, sin sumarlas (D24). */
  netSales: Record<string, string>
  sales: number
  /** Pedidos distintos; null o sin dar si no se sabe. */
  orders?: number | null
  first: string | null
  last: string | null
  timeZone: string
}

export function ImportFigures({ netSales, sales, orders = null, first, last, timeZone }: Props) {
  const amounts = Object.entries(netSales)
  const days = first && last ? [localDay(first, timeZone), localDay(last, timeZone)] : []
  return (
    <dl className="import-figures">
      <div>
        <dt>{t('Ventas netas')}</dt>
        <dd>
          {amounts.length === 0 && '—'}
          {amounts.map(([currency, amount]) => <span key={currency}>{formatAmount(amount, currency)}</span>)}
        </dd>
      </div>
      <div>
        <dt>{t('Fechas')}</dt>
        <dd>
          {days.length === 0 && '—'}
          {days.length > 0 && (days[0] === days[1] ? formatDate(days[0]) : `${formatDate(days[0])} – ${formatDate(days[1])}`)}
        </dd>
      </div>
      <div>
        <dt>{t('Líneas de venta')}</dt>
        <dd>
          {formatInteger(sales)}
          {orders !== null && <small>{tn('en {n} pedido', 'en {n} pedidos', { n: orders })}</small>}
        </dd>
      </div>
    </dl>
  )
}
