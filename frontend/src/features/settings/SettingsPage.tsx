/**
 * Ajustes de una empresa: su nombre y su zona horaria (InsightFlow.md §5, D53), sus
 * perfiles de importación (D63) y borrarla (D61).
 *
 * Los cambian el propietario y los administradores (permiso `manage_company`, D19).
 * Lo que los analistas pueden hacer se decide en «Miembros» (D49).
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, CompanyUpdate } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { ROLE_LABELS } from '../../labels'
import { canDeleteCompany, canDownloadData, canViewActivity, canManageCompany, canManageProfiles, canMergeCodes, trialEnded } from '../../permissions'
import { MergesCard } from '../merges/MergesCard'
import { TargetsCard } from '../targets/TargetsCard'
import { ActivityCard } from './ActivityCard'
import { ApiKeysCard } from './ApiKeysCard'
import { DeleteExample } from '../example/DeleteExample'
import { DeleteCompanyCard } from './DeleteCompanyCard'
import { DownloadDataCard } from './DownloadDataCard'
import { ProfilesCard } from './ProfilesCard'
import './Settings.css'

// Sugerencias al escribir; la que vale es la comprobación de la API.
const TIMEZONES = Intl.supportedValuesOf('timeZone')

export function SettingsPage({ company }: { company: Company }) {
  return (
    <>
      <header className="page-header">
        <h1>Ajustes</h1>
        <p className="muted">Los datos de {company.name}.</p>
      </header>
      <div className="stack">
        {canManageCompany(company)
          // Con `key`, al cambiar de empresa no queda lo escrito para la anterior.
          ? <CompanyForm key={company.id} company={company} />
          : !trialEnded(company) && (
            <p className="notice">
              Tu rol ({ROLE_LABELS[company.role]}) no permite cambiar los datos de la empresa. Pide al
              propietario o a un administrador que lo haga.
            </p>
          )}
        {canManageCompany(company) && <TargetsCard key={`targets-${company.id}`} company={company} />}
        {canManageProfiles(company) && <ProfilesCard key={`profiles-${company.id}`} company={company} />}
        {canMergeCodes(company) && <MergesCard key={`merges-${company.id}`} company={company} />}
        {canManageCompany(company) && !company.is_example && <ApiKeysCard key={`keys-${company.id}`} company={company} />}
        {canDownloadData(company) && <DownloadDataCard company={company} />}
        {canViewActivity(company) && <ActivityCard key={`activity-${company.id}`} company={company} />}
        {canDeleteCompany(company) && (company.is_example
          ? (
            <SplitCard titleId="delete-company" title="Borrar la empresa de ejemplo"
                       description="Sus ventas son inventadas: se borra al momento.">
              <div><DeleteExample company={company} className="btn btn-danger" /></div>
            </SplitCard>
          )
          : <DeleteCompanyCard key={`delete-${company.id}`} company={company} />)}
      </div>
    </>
  )
}

function CompanyForm({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [name, setName] = useState(company.name)
  const [timezone, setTimezone] = useState(company.timezone)

  const update = useMutation({
    mutationFn: (changes: CompanyUpdate) => api.updateCompany(company.id, changes),
    onSuccess: (updated) => {
      if (updated.timezone !== company.timezone) {
        // Los días cambian con la zona: lo calculado con la anterior ya no vale.
        queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[1] === company.id })
      }
      setName(updated.name)
      setTimezone(updated.timezone)
      // La respuesta ya es la empresa cambiada: se ve al momento en la barra lateral.
      queryClient.setQueryData<Company[]>(['companies'], (companies) =>
        companies?.map((c) => (c.id === updated.id ? updated : c)))
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
    },
  })

  // Solo se envía lo que cambia.
  const changes: CompanyUpdate = {
    ...(name.trim() !== company.name && { name }),
    ...(timezone.trim() !== company.timezone && { timezone: timezone.trim() }),
  }
  const changed = Object.keys(changes).length > 0

  function submit(event: FormEvent) {
    event.preventDefault()
    update.mutate(changes)
  }

  return (
    <SplitCard titleId="company-data" title="Datos de la empresa"
               description="Los ven todos sus miembros.">
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="settings-name">Nombre</label>
          <input id="settings-name" className="input" value={name} required maxLength={200}
                 onChange={(e) => { setName(e.target.value); update.reset() }} />
        </div>
        <div className="field">
          <label htmlFor="settings-timezone">Zona horaria (nombre IANA)</label>
          <input id="settings-timezone" className="input" value={timezone} required
                 list="timezones" aria-describedby="settings-timezone-hint"
                 onChange={(e) => { setTimezone(e.target.value); update.reset() }} />
          <datalist id="timezones">
            {TIMEZONES.map((zone) => <option key={zone} value={zone} />)}
          </datalist>
          <span id="settings-timezone-hint" className="field-hint">
            Los análisis agrupan las ventas por día, semana y mes en esta zona. Al cambiarla, las
            ventas cercanas a medianoche pueden pasar a otro día. Las ventas guardadas no cambian, y
            los perfiles de importación conservan su propia zona.
          </span>
        </div>
        <ErrorMessage error={update.error} />
        {update.isSuccess && <p role="status" className="notice">Cambios guardados.</p>}
        <div>
          <button type="submit" className="btn btn-primary" disabled={!changed || update.isPending}>
            Guardar los cambios
          </button>
        </div>
      </form>
    </SplitCard>
  )
}
