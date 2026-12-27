/** Cómo se lee una cifra de un informe, según su tipo. La API la manda como texto. */

import { formatAmount, formatDate, formatPercent, formatQuantity } from '../../format'

export function figureText(kind: string, value: string | null | undefined): string {
  if (value === null || value === undefined) return '—'
  if (kind === 'amount') return formatAmount(value)
  if (kind === 'percent') return formatPercent(value)
  if (kind === 'date') return formatDate(value)
  return formatQuantity(value)
}
