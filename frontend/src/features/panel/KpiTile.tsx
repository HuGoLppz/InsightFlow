/**
 * Una tarjeta de indicador: nombre, cifra, variación frente al periodo con el
 * que se compara y cómo se calcula. La dirección de la variación se dice con flecha y texto,
 * no solo con el color.
 */

import { useId } from 'react'
import type { Indicator } from '../../api/types'
import { ArrowDownIcon, ArrowUpIcon, FlatIcon } from '../../components/icons'
import { formatAmount, formatPercentChange, formatQuantity } from '../../format'
import { labels, t } from '../../i18n'

export type KpiKind = 'net_sales' | 'orders' | 'units' | 'average_order_value'

const LABELS = labels({
  net_sales: 'Ventas netas',
  orders: 'Pedidos',
  units: 'Unidades vendidas',
  average_order_value: 'Importe medio por pedido',
} satisfies Record<KpiKind, string>)

const IS_AMOUNT: Record<KpiKind, boolean> = {
  net_sales: true, orders: false, units: false, average_order_value: true,
}

type Props = {
  kind: KpiKind
  currency: string
  current: Indicator
  previous?: Indicator
  change?: Indicator
  definition?: string
}

export function KpiTile({ kind, currency, current, previous, change, definition }: Props) {
  const labelId = useId()
  const isAmount = IS_AMOUNT[kind]

  return (
    <div role="group" aria-labelledby={labelId} className="kpi">
      <span id={labelId} className="kpi-label">{LABELS[kind]}</span>

      {current.available && current.value !== null
        ? (
          <p className="kpi-value">
            <span className="kpi-number">{isAmount ? formatAmount(String(current.value)) : formatQuantity(current.value)}</span>
            {isAmount && <span className="kpi-unit"> {currency}</span>}
          </p>
        )
        : (
          <p className="kpi-value kpi-value-missing">{t('No disponible')}</p>
        )}

      {(change || !current.available || current.value === null) && (
        <div className="kpi-detail">
          {(!current.available || current.value === null) && <p className="kpi-reason">{current.reason}</p>}
          {change && <Change change={change} previous={previous} isAmount={isAmount} currency={currency} />}
        </div>
      )}

      {definition && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          <p>{definition}</p>
        </details>
      )}
    </div>
  )
}

function Change({ change, previous, isAmount, currency }: {
  change: Indicator, previous?: Indicator, isAmount: boolean, currency: string,
}) {
  if (!change.available || change.value === null) {
    return <p className="kpi-reason">{t('Sin variación: {reason}', { reason: change.reason ?? '' })}</p>
  }

  // La dirección es la de la cifra redondeada que se ve: +0,04 % se muestra 0,0 %.
  const rounded = Math.round(Number(change.value) * 10)
  const direction = rounded > 0 ? 'up' : rounded < 0 ? 'down' : 'flat'
  const previousText = previous?.available && previous.value !== null
    ? (isAmount ? formatAmount(String(previous.value), currency) : formatQuantity(previous.value))
    : null

  return (
    <p className="kpi-change">
      <span className={`delta delta-${direction}`}>
        {direction === 'up' ? <ArrowUpIcon /> : direction === 'down' ? <ArrowDownIcon /> : <FlatIcon />}
        <span className="visually-hidden">
          {direction === 'up' ? t('Sube') : direction === 'down' ? t('Baja') : t('Sin cambios')}
        </span>
        {formatPercentChange(change.value)}
      </span>
      {previousText && <span className="kpi-previous">{t('antes {value}', { value: previousText })}</span>}
    </p>
  )
}
