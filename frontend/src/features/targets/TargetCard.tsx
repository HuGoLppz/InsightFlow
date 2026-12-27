/**
 * El objetivo del mes en curso, en el panel (D89): el mes del último día con ventas, no el de
 * hoy. Sin objetivo para ese mes no sale nada.
 */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import { formatDate } from '../../format'
import type { Company } from '../../api/types'
import { monthName } from './months'
import { TargetProgress } from './TargetProgress'
import './Targets.css'
import { t } from '../../i18n'

export function TargetCard({ company }: { company: Company }) {
  const api = useApi()
  const progress = useQuery({
    queryKey: ['target-progress', company.id],
    queryFn: () => api.getTargetProgress(company.id),
  })
  const data = progress.data
  if (!data?.month || data.items.length === 0) return null

  return (
    <section className="card target-card" aria-labelledby="target-title">
      <h2 id="target-title" className="card-title">{t('Objetivo de {month}', { month: monthName(data.month) })}</h2>
      <TargetProgress items={data.items} />
      <p className="muted small">
        {data.last_day
          ? t('Ventas netas del mes hasta el último día con datos ({date}). Son de toda la empresa: no cambian con las fechas ni los filtros del panel.',
              { date: formatDate(data.last_day) })
          : t('Ventas netas del mes hasta el último día con datos. Son de toda la empresa: no cambian con las fechas ni los filtros del panel.')}
      </p>
    </section>
  )
}
