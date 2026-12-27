import type { Company } from '../../api/types'
import { useAlerts } from './useAlerts'

/** El número de avisos sin leer, junto a «Avisos» en la navegación. */
export function AlertCount({ company }: { company: Company }) {
  const unread = useAlerts(company).data?.unread ?? 0
  if (unread === 0) return null
  return <span className="nav-count">{unread > 99 ? '99+' : unread}<span className="visually-hidden"> sin leer</span></span>
}
