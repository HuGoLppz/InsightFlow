/**
 * Avisos (D111): lo que merece atención, con la pantalla que lo explica. Los ve cualquier
 * miembro; leído es de cada persona y se apunta al verlos.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Alert, Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatPercent } from '../../format'
import { canImport } from '../../permissions'
import { useIsShared } from '../auth/session'
import { bucketEnd } from '../panel/period'
import { monthName } from '../targets/months'
import { useAlerts } from './useAlerts'
import { t, tn } from '../../i18n'
import './Alerts.css'

export function AlertsPage({ company }: { company: Company }) {
  return (
    <>
      <PageHeader title={t('Avisos')}>
        <p>{t('Lo que merece una mirada en {company}.', { company: company.name })}</p>
      </PageHeader>
      {/* Con `key`, al cambiar de empresa no queda lo marcado como nuevo en la anterior. */}
      <AlertList key={company.id} company={company} />
    </>
  )
}

function AlertList({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const shared = useIsShared()         // La cuenta compartida solo consulta (D66).
  const alerts = useAlerts(company)
  // Los que estaban sin leer al abrir la pantalla siguen diciendo «Nuevo».
  const [fresh, setFresh] = useState<string[]>([])
  const read = useMutation({
    mutationFn: (ids: string[]) => api.markAlertsRead(company.id, ids),
    onMutate: (ids) => setFresh((old) => [...old, ...ids]),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['alerts', company.id] }),
  })
  const items = alerts.data?.items

  useEffect(() => {
    const unread = items?.filter((alert) => !alert.read).map((alert) => alert.id) ?? []
    if (shared || unread.length === 0 || read.isPending) return
    read.mutate(unread)
    // Solo cuando llegan avisos: si apuntarlos falla, no se reintenta sin parar.
  }, [items]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="stack">
      <ErrorMessage error={alerts.error ?? read.error} />
      {alerts.isPending && <Loading />}
      {items?.length === 0 && <p className="notice">{t('No hay ningún aviso.')}</p>}
      {items && items.length > 0 && (
        <ul className="alert-list" aria-label={t('Avisos')}>
          {items.map((alert) => (
            <AlertItem key={alert.id} company={company} alert={alert}
                       fresh={!alert.read || fresh.includes(alert.id)} />
          ))}
        </ul>
      )}
      <details className="kpi-definition">
        <summary>{t('Cuándo se avisa')}</summary>
        <ul>
          <li>{t('Las ventas netas del último mes completo están un 20 % o más por debajo de las del anterior.')}</li>
          <li>{t('Las devoluciones de ese mes son el doble o más de lo habitual: la media de los 6 meses completos anteriores, con 3 como mínimo. Las anulaciones no cuentan.')}</li>
          <li>{t('Han pasado 35 días o más desde la última venta que se ha importado.')}</li>
          <li>{t('Solo se comparan meses completos, con 3 como mínimo, y cada moneda aparte. Si la situación deja de darse, por ejemplo al revertir una carga, el aviso desaparece.')}</li>
        </ul>
      </details>
    </div>
  )
}

function AlertItem({ company, alert, fresh }: { company: Company, alert: Alert, fresh: boolean }) {
  const { title, text, to, action } = describe(company, alert)
  return (
    <li className="card alert-item">
      <h2 className="card-title">{title}{fresh && <> <span className="badge badge-info">{t('Nuevo')}</span></>}</h2>
      <p>{text}</p>
      <p><Link to={to}>{action}</Link></p>
    </li>
  )
}

/** Las frases de cada aviso, enteras, y la pantalla que lo explica. */
function describe(company: Company, alert: Alert) {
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
