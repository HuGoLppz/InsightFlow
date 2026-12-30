/**
 * Quién hizo qué y cuándo (D116). Lo ven el propietario y los administradores; se conserva 12
 * meses. La lista se pide al abrirla.
 */

import { useInfiniteQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { formatDateTime } from '../../format'
import { about, actionLabel, KINDS } from './activity'
import { t } from '../../i18n'

export function ActivityCard({ company }: { company: Company }) {
  const [shown, setShown] = useState(false)
  return (
    <SplitCard titleId="activity-title" title={t('Registro de actividad')}
               description={t('Quién importó, confirmó o revirtió una carga y quién cambió perfiles, personas, ajustes, vistas compartidas, notas o códigos unidos. Se guarda 12 meses.')}>
      {shown
        ? <ActivityList company={company} />
        : <div><button type="button" className="btn btn-secondary" onClick={() => setShown(true)}>{t('Ver la actividad')}</button></div>}
    </SplitCard>
  )
}

function ActivityList({ company }: { company: Company }) {
  const api = useApi()
  const [kind, setKind] = useState('')
  const activity = useInfiniteQuery({
    queryKey: ['activity', company.id, kind],
    queryFn: ({ pageParam }) => api.listActivity(company.id, kind || undefined, pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    staleTime: 0,
  })
  const entries = activity.data?.pages.flatMap((page) => page.items)

  return (
    <div className="stack">
      <div className="field">
        <label htmlFor="activity-kind">{t('Tipo de actividad')}</label>
        <select id="activity-kind" className="select" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">{t('Todas')}</option>
          {KINDS.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
        </select>
      </div>
      {activity.isPending && <Loading shape="rows" text={t('Cargando la actividad…')} />}
      <ErrorMessage error={activity.error} />
      {entries?.length === 0 && <p className="muted small">{t('No hay actividad de este tipo.')}</p>}
      {entries && entries.length > 0 && (
        <ul className="settings-list" aria-label={t('Actividad')}>
          {entries.map((entry) => (
            <li key={entry.id}>
              <span className="settings-list-name">
                <strong>{entry.user_name ?? t('Usuario eliminado')}</strong> · {actionLabel(entry)}
                {about(entry) && <span className="muted small settings-list-detail">{about(entry)}</span>}
                <span className="muted small settings-list-detail">
                  {formatDateTime(entry.created_at, company.timezone)}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
      {activity.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={activity.isFetchingNextPage}
                  onClick={() => void activity.fetchNextPage()}>
            {t('Ver más actividad')}
          </button>
        </div>
      )}
    </div>
  )
}
