/**
 * Las cifras de una empresa en «Elige una empresa», para quien tiene varias (D110): su último
 * mes completo. Nunca se suman entre empresas, ni entre monedas.
 */

import type { CompanyOverview } from '../../api/types'
import { formatAmount, formatDate, formatDateTime, formatPercentChange, formatQuantity } from '../../format'
import { monthName } from '../targets/months'
import { t } from '../../i18n'

export function CompanyFigures({ overview, timezone }: { overview: CompanyOverview, timezone: string }) {
  const { month, last_day, last_load_at, unread_alerts, by_currency } = overview
  return (
    <div className="company-figures">
      {month && by_currency.length > 0 && (
        <>
          <p className="muted small">{t('Ventas netas de {month}, comparadas con el mes anterior', { month: monthName(month) })}</p>
          {by_currency.map((block) => (
            <p key={block.currency}>
              <strong className="num">{formatAmount(block.net_sales, block.currency)}</strong>
              {' · '}
              {block.change.available && block.change.value !== null
                ? formatPercentChange(block.change.value)
                : <span className="muted">{t('Sin variación: {reason}', { reason: block.change.reason ?? '' })}</span>}
              {' · '}
              {block.orders.available && block.orders.value !== null
                ? t('Pedidos: {orders}', { orders: formatQuantity(block.orders.value) })
                : <span className="muted">{t('Pedidos no disponibles: {reason}', { reason: block.orders.reason ?? '' })}</span>}
            </p>
          ))}
        </>
      )}
      {month && by_currency.length === 0 && <p className="muted small">{t('Sin ventas en {month}.', { month: monthName(month) })}</p>}
      {!month && last_day && <p className="muted small">{t('Todavía no hay ningún mes completo.')}</p>}
      <p className="muted small">
        {last_day ? t('Última venta: {day}', { day: formatDate(last_day) }) : t('Sin ventas confirmadas')}
        {last_load_at && ` · ${t('Última carga: {date}', { date: formatDateTime(last_load_at, timezone) })}`}
      </p>
      {unread_alerts > 0 && <p><span className="badge badge-warn">{t('Avisos sin leer: {count}', { count: unread_alerts })}</span></p>}
    </div>
  )
}
