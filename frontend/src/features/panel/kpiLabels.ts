import { labels } from '../../i18n'
import type { KpiKind } from './KpiTile'

export const KPI_LABELS = labels({
  net_sales: 'Ventas netas',
  orders: 'Pedidos',
  units: 'Unidades vendidas',
  average_order_value: 'Importe medio por pedido',
} satisfies Record<KpiKind, string>)
