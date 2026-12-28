import { formatQuantity } from '../../format'
import { t } from '../../i18n'

/** «cada 20 días»: el intervalo habitual entre compras (D76). */
export function every(interval: string): string {
  return Number(interval) === 1 ? t('cada día') : t('cada {days} días', { days: formatQuantity(interval) })
}
