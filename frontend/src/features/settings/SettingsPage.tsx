/**
 * Ajustes de una empresa, por apartados (D134): sus datos (InsightFlow.md §5, D53, D114), sus objetivos
 * (D89), sus archivos (D63, D118), sus conexiones (D93, D109), y llevarse los datos o borrarla (D96, D61).
 *
 * Los cambian el propietario y los administradores (permiso `manage_company`, D19).
 * Lo que los analistas pueden hacer se decide en «Miembros» (D49).
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CompanyUpdate } from '../../api/types'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { TimezoneField } from '../../components/TimezoneField'
import { ROLE_LABELS } from '../../labels'
import { canDeleteCompany, canDownloadData, canManageAssistants, canManageCompany, canManageProfiles, canMergeCodes, trialEnded } from '../../permissions'
import { MONTHS } from '../targets/months'
import { MergesCard } from '../merges/MergesCard'
import { TargetsCard } from '../targets/TargetsCard'
import { ApiKeysCard } from './ApiKeysCard'
import { AssistantKeysCard } from './AssistantKeysCard'
import { BenchmarkCard } from '../benchmark/BenchmarkCard'
import { ConnectionsCard } from './ConnectionsCard'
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

export type SettingsView = 'company' | 'targets' | 'files' | 'connections' | 'copy'

/** Dónde está ahora cada apartado, cuando «Ajustes» era una sola pantalla (D134). */
const OLD_ANCHORS: Record<string, string> = {
  '#targets-title': 'objetivos', '#profiles-title': 'archivos', '#merges-title': 'archivos',
  '#api-keys-title': 'conexiones', '#download-data': 'copia', '#delete-company': 'copia', '#activity-title': 'miembros',
}

export function SettingsPage({ company, view }: { company: Company, view: SettingsView }) {
  const { hash } = useLocation()
  if (view === 'company' && OLD_ANCHORS[hash]) {
    return <Navigate to={`/empresas/${company.id}/ajustes/${OLD_ANCHORS[hash]}${hash}`} replace />
  }
  // Con `key`, al cambiar de empresa no queda lo escrito para la anterior.
  const cards = {
    company: () => [
      canManageCompany(company) && <CompanyForm key={company.id} company={company} />,
      !company.is_example && <BenchmarkCard key={`benchmark-${company.id}`} company={company} />,
    ],
    targets: () => [canManageCompany(company) && <TargetsCard key={`targets-${company.id}`} company={company} />],
    files: () => [
      canManageProfiles(company) && <ProfilesCard key={`profiles-${company.id}`} company={company} />,
      canMergeCodes(company) && <MergesCard key={`merges-${company.id}`} company={company} />,
    ],
    connections: () => [
      canManageCompany(company) && !company.is_example && <ConnectionsCard key={`shops-${company.id}`} company={company} />,
      canManageCompany(company) && !company.is_example && <ApiKeysCard key={`keys-${company.id}`} company={company} />,
      canManageAssistants(company) && <AssistantKeysCard key={`assistants-${company.id}`} company={company} />,
    ],
    copy: () => [
      canDownloadData(company) && <DownloadDataCard key="download" company={company} />,
      canDeleteCompany(company) && (company.is_example
        ? (
          <SplitCard key="example" titleId="delete-company" title={t('Borrar la empresa de ejemplo')}
                     description={t('Sus ventas son inventadas: se borra al momento.')}>
            <div><DeleteExample company={company} className="btn btn-danger" /></div>
          </SplitCard>
        )
        : <DeleteCompanyCard key={`delete-${company.id}`} company={company} />),
    ],
  }[view]().filter(Boolean)
  const { title, text } = headings[view](company)
  const denied = view === 'company' ? !canManageCompany(company) : cards.length === 0

  return (
    <>
      <PageHeader title={title}><p>{text}</p></PageHeader>
      <div className="stack">
        {denied && (
          <p className="notice">
            {trialEnded(company) ? t('La prueba ha terminado: estos ajustes ya no se pueden cambiar.')
              : view === 'company'
                ? t('Tu rol ({role}) no permite cambiar los datos de la empresa. Pide al propietario o a un administrador que lo haga.',
                  { role: ROLE_LABELS[company.role] })
                : t('Tu rol ({role}) no permite cambiar estos ajustes. Pide al propietario o a un administrador que lo haga.',
                  { role: ROLE_LABELS[company.role] })}
          </p>
        )}
        {cards}
      </div>
    </>
  )
}

const headings: Record<SettingsView, (company: Company) => { title: string, text: string }> = {
  company: ({ name }) => ({ title: t('Empresa'), text: t('Los datos de {company}.', { company: name }) }),
  targets: () => ({ title: t('Objetivos'), text: t('Cuánto quieres vender cada mes. «Hoy» dice cómo vas.') }),
  files: () => ({ title: t('Archivos'), text: t('Cómo se leen los archivos que importas y los códigos que son lo mismo.') }),
  connections: () => ({ title: t('Conexiones'), text: t('Tu tienda de internet y otros programas que suben datos o que los consultan.') }),
  copy: () => ({ title: t('Copia y borrado'), text: t('Llevarte todos los datos o borrar la empresa.') }),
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
        <TimezoneField id="settings-timezone" value={timezone}
                       hint={t('Los análisis agrupan las ventas por día, semana y mes en esta zona. Al cambiarla, las ventas cercanas a medianoche pueden pasar a otro día. Las ventas guardadas no cambian, y los perfiles de importación conservan su propia zona.')}
                       onChange={(zone) => { setTimezone(zone); update.reset() }} />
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
