/** Elegir una de las empresas del usuario o crear una nueva (D22). */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CompanyOverview } from '../../api/types'
import { BrandMark } from '../../components/BrandMark'
import { ErrorMessage } from '../../components/ErrorMessage'
import { daysLeft, formatDateTime } from '../../format'
import { ROLE_LABELS } from '../../labels'
import { useIsShared, useSession } from '../auth/session'
import { SessionLine } from '../auth/SessionMenu'
import { ExampleTag } from '../example/ExampleTag'
import { TryExample } from '../example/TryExample'
import { PendingDeletions } from './PendingDeletions'
import { CompanyFigures } from './CompanyFigures'
import './CompanyPicker.css'
import { t } from '../../i18n'

// La misma zona por defecto que la API (D24).
const DEFAULT_TIMEZONE = 'Europe/Madrid'

type Props = {
  companies: Company[]
  onCreated: (company: Company) => void
}

export function CompanyPicker({ companies, onCreated }: Props) {
  const shared = useIsShared()
  const trial = useSession()?.user.trial ?? null       // El de la cuenta (D94), no el de una empresa.
  const trialEnd = trial && formatDateTime(trial.ends_at, Intl.DateTimeFormat().resolvedOptions().timeZone)
  const ended = trial?.days_left === 0
  const api = useApi()
  const several = companies.length > 1
  const overview = useQuery({
    queryKey: ['companies-overview'], queryFn: api.getCompaniesOverview, enabled: several,
  })
  return (
    <main className={shared ? 'picker picker-single' : 'picker'}>
      <div className="brand picker-brand"><BrandMark /><span>InsightFlow</span></div>

      <section className="card picker-card" aria-labelledby="picker-title">
        <h1 id="picker-title">{t('Elige una empresa')}</h1>
        {several && (
          <>
            <ErrorMessage error={overview.error} />
            <p className="muted small picker-note">{t('Cada empresa, por separado: sus cifras no se suman.')}</p>
          </>
        )}
        {companies.length === 0
          ? <p className="muted">{t('Todavía no tienes ninguna empresa.')}{!shared && !ended && ` ${t('Crea la primera.')}`}</p>
          : (
            <ul className="company-list">
              {companies.map((company) => (
                <li key={company.id}>
                  <Link to={`/empresas/${company.id}`} className="company-link">
                    <span className="company-initial" aria-hidden="true">
                      {company.name.trim().charAt(0).toUpperCase()}
                    </span>
                    <span className="company-text">
                      <span className="company-name">{company.name}</span>
                      <ExampleTag company={company} />
                      <span className="muted small">{company.timezone}</span>
                    </span>
                    <span className="badge">{ROLE_LABELS[company.role]}</span>
                  </Link>
                  <Figures overview={overview.data?.find((o) => o.id === company.id)} company={company} />
                </li>
              ))}
            </ul>
          )}
      </section>

      <div className="picker-side">
        {!shared && !ended && <CreateCompanyForm onCreated={onCreated} />}
        {!shared && !ended && !companies.some((c) => c.is_example) && (
          <section className="card picker-card" aria-labelledby="try-example">
            <h2 id="try-example" className="card-title">{t('¿Solo quieres probar?')}</h2>
            <TryExample onCreated={onCreated} />
          </section>
        )}
        {trial && (ended
          ? <p className="notice">{t('Tu prueba terminó el {date}. Ya no puedes crear empresas, pero sí consultar las que tienes.', { date: trialEnd ?? '' })}</p>
          : <p className="muted small">{t('Tu prueba: {left}, hasta el {date}.', { left: daysLeft(trial.days_left), date: trialEnd ?? '' })}</p>)}
        <PendingDeletions />
      </div>
      <div className="picker-session"><SessionLine /></div>
    </main>
  )
}

function Figures({ overview, company }: { overview: CompanyOverview | undefined, company: Company }) {
  return overview ? <CompanyFigures overview={overview} timezone={company.timezone} /> : null
}

function CreateCompanyForm({ onCreated }: { onCreated: (company: Company) => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [timezone, setTimezone] = useState(DEFAULT_TIMEZONE)

  const create = useMutation({
    mutationFn: api.createCompany,
    onSuccess: (company) => {
      // Se añade a la lista al momento, para poder entrar sin esperar a recargarla.
      queryClient.setQueryData<Company[]>(['companies'], (old = []) => [...old, company])
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
      onCreated(company)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate({ name, timezone })
  }

  return (
    <section className="card picker-card" aria-labelledby="create-company">
      <h2 id="create-company" className="card-title">{t('Crear una empresa')}</h2>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="company-name">{t('Nombre')}</label>
          <input id="company-name" className="input" value={name}
                 onChange={(e) => setName(e.target.value)} required maxLength={200} />
        </div>
        <div className="field">
          <label htmlFor="company-timezone">{t('Zona horaria (nombre IANA)')}</label>
          <input id="company-timezone" className="input" value={timezone}
                 onChange={(e) => setTimezone(e.target.value)} required />
          <span className="field-hint">
            {t('Los indicadores agrupan las ventas por día, semana y mes en esta zona.')}
          </span>
        </div>
        <ErrorMessage error={create.error} />
        <div>
          <button type="submit" className="btn btn-primary" disabled={create.isPending}>{t('Crear empresa')}</button>
        </div>
      </form>
    </section>
  )
}
