/**
 * Ajustes de una empresa: su nombre, su zona horaria, su semana y su año (InsightFlow.md §5, D53, D114), sus
 * perfiles de importación (D63) y borrarla (D61).
 *
 * Los cambian el propietario y los administradores (permiso `manage_company`, D19).
 * Lo que los analistas pueden hacer se decide en «Miembros» (D49).
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, CompanyUpdate } from '../../api/types'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { ROLE_LABELS } from '../../labels'
import { canDeleteCompany, canDownloadData, canManageAssistants, canViewActivity, canManageCompany, canManageProfiles, canMergeCodes, trialEnded } from '../../permissions'
import { MONTHS } from '../targets/months'
import { MergesCard } from '../merges/MergesCard'
import { TargetsCard } from '../targets/TargetsCard'
import { ActivityCard } from './ActivityCard'
import { ApiKeysCard } from './ApiKeysCard'
import { AssistantKeysCard } from './AssistantKeysCard'
import { BenchmarkCard } from '../benchmark/BenchmarkCard'
import { DeleteExample } from '../example/DeleteExample'
import { DeleteCompanyCard } from './DeleteCompanyCard'
import { DownloadDataCard } from './DownloadDataCard'
import { ProfilesCard } from './ProfilesCard'
import './Settings.css'
import { labels, t } from '../../i18n'

// El índice es el valor que guarda la API: 0 es el lunes.
const WEEKDAYS = labels({
  0: 'Lunes', 1: 'Martes', 2: 'Miércoles', 3: 'Jueves', 4: 'Viernes', 5: 'Sábado', 6: 'Domingo',
})

// Sugerencias al escribir; la que vale es la comprobación de la API.
const TIMEZONES = Intl.supportedValuesOf('timeZone')

export function SettingsPage({ company }: { company: Company }) {
  return (
    <>
      <PageHeader title={t('Ajustes')}>
        <p>{t('Los datos de {company}.', { company: company.name })}</p>
      </PageHeader>
      <div className="stack">
        <SettingsIndex company={company} />
        {canManageCompany(company)
          // Con `key`, al cambiar de empresa no queda lo escrito para la anterior.
          ? <CompanyForm key={company.id} company={company} />
          : !trialEnded(company) && (
            <p className="notice">
              {t('Tu rol ({role}) no permite cambiar los datos de la empresa. Pide al propietario o a un administrador que lo haga.',
                { role: ROLE_LABELS[company.role] })}
            </p>
          )}
        {canManageCompany(company) && <TargetsCard key={`targets-${company.id}`} company={company} />}
        {canManageProfiles(company) && <ProfilesCard key={`profiles-${company.id}`} company={company} />}
        {canMergeCodes(company) && <MergesCard key={`merges-${company.id}`} company={company} />}
        {canManageCompany(company) && !company.is_example && <ApiKeysCard key={`keys-${company.id}`} company={company} />}
        {canManageAssistants(company) && <AssistantKeysCard key={`assistants-${company.id}`} company={company} />}
        {!company.is_example && <BenchmarkCard key={`benchmark-${company.id}`} company={company} />}
        {canDownloadData(company) && <DownloadDataCard company={company} />}
        {canViewActivity(company) && <ActivityCard key={`activity-${company.id}`} company={company} />}
        {canDeleteCompany(company) && (company.is_example
          ? (
            <SplitCard titleId="delete-company" title={t('Borrar la empresa de ejemplo')}
                       description={t('Sus ventas son inventadas: se borra al momento.')}>
              <div><DeleteExample company={company} className="btn btn-danger" /></div>
            </SplitCard>
          )
          : <DeleteCompanyCard key={`delete-${company.id}`} company={company} />)}
      </div>
    </>
  )
}

/** La pantalla es larga: de aquí se salta a cada apartado. Solo salen los que ve tu rol. */
function SettingsIndex({ company }: { company: Company }) {
  const sections = [
    { id: 'company-data', label: t('Datos'), shown: canManageCompany(company) },
    { id: 'targets-title', label: t('Objetivos'), shown: canManageCompany(company) },
    { id: 'profiles-title', label: t('Perfiles'), shown: canManageProfiles(company) },
    { id: 'merges-title', label: t('Repetidos'), shown: canMergeCodes(company) },
    { id: 'api-keys-title', label: t('Subida automática'), shown: canManageCompany(company) && !company.is_example },
    { id: 'benchmark', label: t('Comparación'), shown: !company.is_example },
    { id: 'download-data', label: t('Descargar datos'), shown: canDownloadData(company) },
    { id: 'activity-title', label: t('Actividad'), shown: canViewActivity(company) },
    { id: 'delete-company', label: t('Borrar empresa'), shown: canDeleteCompany(company) },
  ].filter((section) => section.shown)
  if (sections.length < 3) return null
  return (
    <nav className="section-index" aria-label={t('Apartados de ajustes')}>
      {sections.map(({ id, label }) => <a key={id} href={`#${id}`}>{label}</a>)}
    </nav>
  )
}

function CompanyForm({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [name, setName] = useState(company.name)
  const [timezone, setTimezone] = useState(company.timezone)
  const [weekStart, setWeekStart] = useState(company.week_start)
  const [yearStart, setYearStart] = useState(company.year_start_month)

  const update = useMutation({
    mutationFn: (changes: CompanyUpdate) => api.updateCompany(company.id, changes),
    onSuccess: (updated) => {
      if (updated.timezone !== company.timezone || updated.week_start !== company.week_start
          || updated.year_start_month !== company.year_start_month) {
        // Los días, las semanas y los años cambian: lo calculado con la anterior ya no vale.
        queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[1] === company.id })
      }
      setName(updated.name)
      setTimezone(updated.timezone)
      setWeekStart(updated.week_start)
      setYearStart(updated.year_start_month)
      // La respuesta ya es la empresa cambiada: se ve al momento en la cabecera.
      queryClient.setQueryData<Company[]>(['companies'], (companies) =>
        companies?.map((c) => (c.id === updated.id ? updated : c)))
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
    },
  })

  // Solo se envía lo que cambia.
  const changes: CompanyUpdate = {
    ...(name.trim() !== company.name && { name }),
    ...(timezone.trim() !== company.timezone && { timezone: timezone.trim() }),
    ...(weekStart !== company.week_start && { week_start: weekStart }),
    ...(yearStart !== company.year_start_month && { year_start_month: yearStart }),
  }
  const changed = Object.keys(changes).length > 0

  function submit(event: FormEvent) {
    event.preventDefault()
    update.mutate(changes)
  }

  return (
    <SplitCard titleId="company-data" title={t('Datos de la empresa')}
               description={t('Los ven todos sus miembros.')}>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="settings-name">{t('Nombre')}</label>
          <input id="settings-name" className="input" value={name} required maxLength={200}
                 onChange={(e) => { setName(e.target.value); update.reset() }} />
        </div>
        <div className="field">
          <label htmlFor="settings-timezone">{t('Zona horaria (nombre IANA)')}</label>
          <input id="settings-timezone" className="input" value={timezone} required
                 list="timezones" aria-describedby="settings-timezone-hint"
                 onChange={(e) => { setTimezone(e.target.value); update.reset() }} />
          <datalist id="timezones">
            {TIMEZONES.map((zone) => <option key={zone} value={zone} />)}
          </datalist>
          <span id="settings-timezone-hint" className="field-hint">
            {t('Los análisis agrupan las ventas por día, semana y mes en esta zona. Al cambiarla, las ventas cercanas a medianoche pueden pasar a otro día. Las ventas guardadas no cambian, y los perfiles de importación conservan su propia zona.')}
          </span>
        </div>
        <div className="field">
          <label htmlFor="settings-week">{t('La semana empieza en')}</label>
          <select id="settings-week" className="select" value={weekStart} aria-describedby="settings-week-hint"
                  onChange={(e) => { setWeekStart(Number(e.target.value)); update.reset() }}>
            {Object.values(WEEKDAYS).map((day, index) => <option key={index} value={index}>{day}</option>)}
          </select>
          <span id="settings-week-hint" className="field-hint">
            {t('Cambia los gráficos por semana, «Horarios» y el informe semanal por correo. No cambia ninguna venta.')}
          </span>
        </div>
        <div className="field">
          <label htmlFor="settings-year">{t('El año empieza en')}</label>
          <select id="settings-year" className="select" value={yearStart} aria-describedby="settings-year-hint"
                  onChange={(e) => { setYearStart(Number(e.target.value)); update.reset() }}>
            {MONTHS.map((month, index) => <option key={month} value={index + 1}>{month}</option>)}
          </select>
          <span id="settings-year-hint" className="field-hint">
            {t('Cambia el atajo «Este año» y los objetivos, que van por años. Si no empieza en enero, un año se escribe así: 2026-27. No cambia ninguna venta ni los análisis por meses.')}
          </span>
        </div>
        <ErrorMessage error={update.error} />
        {update.isSuccess && <p role="status" className="notice">{t('Cambios guardados.')}</p>}
        <div>
          <button type="submit" className="btn btn-primary" disabled={!changed || update.isPending}>
            {t('Guardar los cambios')}
          </button>
        </div>
      </form>
    </SplitCard>
  )
}
