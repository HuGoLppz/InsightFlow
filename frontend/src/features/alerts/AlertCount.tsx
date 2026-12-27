import type { Company } from '../../api/types'
import { useAlerts } from './useAlerts'
import { t } from '../../i18n'

/** El número de avisos sin leer, junto a «Avisos» en la navegación. */
export function AlertCount({ company }: { company: Company }) {
  const unread = useAlerts(company).data?.unread ?? 0
  if (unread === 0) return null
  return <span className="nav-count">{unread > 99 ? '99+' : unread}<span className="visually-hidden"> {t('sin leer')}</span></span>
}
