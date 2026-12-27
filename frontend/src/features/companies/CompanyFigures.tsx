/**
 * Las cifras de una empresa en «Elige una empresa», para quien tiene varias (D110): su último
 * mes completo. Nunca se suman entre empresas, ni entre monedas.
 */

import type { CompanyOverview } from '../../api/types'
import { formatAmount, formatDate, formatDateTime, formatPercentChange, formatQuantity } from '../../format'
import { monthName } from '../targets/months'

export function CompanyFigures({ overview, timezone }: { overview: CompanyOverview, timezone: string }) {
  const { month, last_day, last_load_at, unread_alerts, by_currency } = overview
  return (
    <div className="company-figures">
      {month && by_currency.length > 0 && (
        <>
          <p className="muted small">Ventas netas de {monthName(month)}, comparadas con el mes anterior</p>
          {by_currency.map((block) => (
            <p key={block.currency}>
              <strong className="num">{formatAmount(block.net_sales, block.currency)}</strong>
              {' · '}
              {block.change.available && block.change.value !== null
                ? formatPercentChange(block.change.value)
                : <span className="muted">Sin variación: {block.change.reason}</span>}
              {' · '}
              {block.orders.available && block.orders.value !== null
                ? `Pedidos: ${formatQuantity(block.orders.value)}`
                : <span className="muted">Pedidos no disponibles: {block.orders.reason}</span>}
            </p>
          ))}
        </>
      )}
      {month && by_currency.length === 0 && <p className="muted small">Sin ventas en {monthName(month)}.</p>}
      {!month && last_day && <p className="muted small">Todavía no hay ningún mes completo.</p>}
      <p className="muted small">
        {last_day ? `Última venta: ${formatDate(last_day)}` : 'Sin ventas confirmadas'}
        {last_load_at && ` · Última carga: ${formatDateTime(last_load_at, timezone)}`}
      </p>
      {unread_alerts > 0 && <p><span className="badge badge-warn">Avisos sin leer: {unread_alerts}</span></p>}
    </div>
  )
}
