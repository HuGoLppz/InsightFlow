/**
 * Los tres primeros pasos, en el panel vacío de una empresa (D92). No se guarda nada: el estado
 * sale de sus cargas. Al confirmar la primera desaparece, porque ya hay panel.
 */

import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { canImport, trialEnded } from '../../permissions'
import { useIsShared, useSession } from '../auth/session'
import { TryExample } from './TryExample'
import './Example.css'
import { t } from '../../i18n'

export function FirstSteps({ company }: { company: Company }) {
  const api = useApi()
  const navigate = useNavigate()
  const shared = useIsShared()
  const accountEnded = useSession()?.user.trial?.days_left === 0
  const batches = useQuery({
    queryKey: ['batches', company.id, 'first-steps'],
    queryFn: () => api.listBatches(company.id, { limit: 20 }),
  })
  const items = batches.data?.items ?? []
  // La que se puede revisar ya; si no, la que se está procesando.
  const waiting = items.find((b) => b.status === 'pending_review')
    ?? items.find((b) => b.status === 'queued' || b.status === 'processing')
  const allowed = canImport(company)
  const base = `/empresas/${company.id}`

  return (
    <div className="card first-steps">
      <h2>{t('Aún no hay ventas confirmadas')}</h2>
      <p className="muted">{t('Las cifras aparecen al terminar estos pasos.')}</p>
      <ErrorMessage error={batches.error} />
      {batches.isPending ? <Loading /> : (
        <ol aria-label={t('Primeros pasos')}>
          <Step number={1} title={t('Crea tu empresa')} done />
          <Step number={2} title={t('Importa tu archivo de ventas')} done={waiting !== undefined}>
            {allowed && !waiting && <Link to={`${base}/datos/importar`} className="btn btn-primary">{t('Importar un archivo')}</Link>}
          </Step>
          <Step number={3} title={t('Revisa la carga y confírmala')}>
            {allowed && waiting && (
              <Link to={`${base}/datos/cargas/${waiting.id}`} className="btn btn-primary">
                {waiting.status === 'pending_review' ? t('Revisar la carga') : t('Ver cómo va la carga')}
              </Link>
            )}
          </Step>
        </ol>
      )}
      {!allowed && !trialEnded(company) && (
        <p className="muted">
          {t('Tu rol no permite importar: pide al propietario o a un administrador de la empresa que lo haga.')}
        </p>
      )}
      {!shared && !accountEnded && <TryExample onCreated={(created) => navigate(`/empresas/${created.id}`)} />}
    </div>
  )
}

function Step({ number, title, done = false, children }: {
  number: number, title: string, done?: boolean, children?: ReactNode
}) {
  return (
    <li className={done ? 'first-step is-done' : 'first-step'}>
      <span className="first-step-number" aria-hidden="true">{done ? '✓' : number}</span>
      <div className="first-step-text">
        <strong>{title}</strong>
        {done && <span className="muted small">{t('Hecho')}</span>}
        {children}
      </div>
    </li>
  )
}
