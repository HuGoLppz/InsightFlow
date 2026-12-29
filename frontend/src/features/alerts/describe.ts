/** Lo que dice cada aviso (D111), en «Avisos» y en «Hoy». */

import type { Alert, Company } from '../../api/types'
import { formatAmount, formatDate, formatPercent } from '../../format'
import { t, tn } from '../../i18n'
import { canImport } from '../../permissions'
import { bucketEnd } from '../panel/period'
import { monthName } from '../targets/months'

/** Las frases de cada aviso, enteras, y la pantalla que lo explica. */
export function describe(company: Company, alert: Alert) {
  const base = `/empresas/${company.id}`
  if (alert.kind === 'no_data') {
    return {
      title: tn('Hace {n} día que no hay ventas nuevas', 'Hace {n} días que no hay ventas nuevas', { n: alert.days ?? 0 }),
      text: t('La última venta es del {date}. Importa un archivo más reciente para seguir al día.',
              { date: formatDate(alert.period) }),
      to: canImport(company) ? `${base}/datos/importar` : `${base}/datos/cargas`,
      action: canImport(company) ? t('Importar un archivo') : t('Ver las cargas'),
    }
  }
  const month = monthName(alert.period)
  const range = `desde=${alert.period}&hasta=${bucketEnd(alert.period, 'month')}`
  const money = (value: string | null | undefined) => formatAmount(value ?? '0', alert.currency)
  if (alert.kind === 'sales_drop') {
    const before = new Date(`${alert.period}T00:00:00Z`)
    before.setUTCDate(0)
    const end = before.toISOString().slice(0, 10)
    return {
      title: t('Las ventas netas de {month} bajaron', { month }),
      text: t('Fueron {sales}, un {percent} menos que el mes anterior ({before}).', {
        sales: money(alert.value), percent: formatPercent(Math.abs(Number(alert.change_pct))),
        before: money(alert.reference),
      }),
      to: `${base}?${range}&comparar=fechas&comparar_desde=${end.slice(0, 7)}-01&comparar_hasta=${end}`,
      action: t('Ver ese mes'),
    }
  }
  return {
    title: t('Muchas devoluciones en {month}', { month }),
    text: tn('Fueron {returns}, cuando lo habitual son {usual} al mes (la media del mes anterior).',
             'Fueron {returns}, cuando lo habitual son {usual} al mes (la media de los {n} meses anteriores).',
             { returns: money(alert.value), usual: money(alert.reference), n: alert.months ?? 0 }),
    to: `${base}/ventas/devoluciones?${range}`,
    action: t('Ver las devoluciones de ese mes'),
  }
}
