/** Cómo se lee una cifra de un informe, según su tipo. La API la manda como texto. */

import { formatAmount, formatDate, formatPercent, formatQuantity } from '../../format'
import { t } from '../../i18n'

export function figureText(kind: string, value: string | null | undefined): string {
  if (value === null || value === undefined) return '—'
  if (kind === 'amount') return formatAmount(value)
  if (kind === 'percent') return formatPercent(value)
  if (kind === 'date') return formatDate(value)
  return formatQuantity(value)
}

/** Cuánto ha cambiado, sin signo (D120): un porcentaje cambia en puntos. */
export function changeText(kind: string, value: string): string {
  return kind === 'percent' ? t('{n} puntos', { n: formatQuantity(value) }) : figureText(kind, value)
}

/** Las cifras que, si suben, son buena noticia; en las demás la diferencia no lleva color. */
export const GOOD_WHEN_UP = new Set([
  'net_sales', 'orders', 'units', 'average_order_value', 'customers', 'products', 'margin', 'margin_pct',
])
