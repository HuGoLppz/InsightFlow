/** «49 días» y «hace 49 días», con una mediana que puede acabar en ,5. */

import { formatQuantity } from '../../format'
import { t } from '../../i18n'

export function days(value: string): string {
  const vars = { days: formatQuantity(value) }
  return Number(value) === 1 ? t('{days} día', vars) : t('{days} días', vars)
}

export function ago(value: string): string {
  const vars = { days: formatQuantity(value) }
  return Number(value) === 1 ? t('hace {days} día', vars) : t('hace {days} días', vars)
}
