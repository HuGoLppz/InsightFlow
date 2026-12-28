/**
 * «Informes» (D99): se abre con informes ya hechos y con los guardados. De uno cualquiera se
 * parte, y se quitan y ponen columnas; nunca hay un constructor vacío. Qué se puede pedir y
 * todas las cifras los da la API.
 */

import { useQuery } from '@tanstack/react-query'
import { Link, Navigate, useLocation, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, ReportCatalog, SavedView } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { NoSales } from '../panel/NoSales'
import { fromAddress, templateAddress } from './definition'
import { ReportView } from './ReportView'
import '../panel/Panel.css'
import '../geography/Analysis.css'
import './Reports.css'
import { t } from '../../i18n'

export function ReportsPage({ company }: { company: Company }) {
  const api = useApi()
  const [params] = useSearchParams()
  const location = useLocation()
  const coverage = useQuery({ queryKey: ['coverage', company.id], queryFn: () => api.getCoverage(company.id) })
  const catalog = useQuery({
    queryKey: ['report-catalog', company.id], queryFn: () => api.getReportCatalog(company.id),
  })
  const definition = fromAddress(params)
  // Al abrir otro informe (u otra vista guardada) la pantalla empieza de cero.
  const opened = `${params.get('informe')}-${params.get('vista')}-${(location.state as { view?: number } | null)?.view ?? ''}`

  return (
    <div className="reports-page">
      <PageHeader title={t('Informes a medida')}>
        <p className="no-print">
          {t('Parte de un informe ya hecho y quita o pon columnas. Las cifras se calculan como en las demás pantallas, con las ventas confirmadas de {name}.',
             { name: company.name })}
        </p>
      </PageHeader>
      {(coverage.isPending || catalog.isPending) && <Loading shape="page" />}
      <ErrorMessage error={coverage.error ?? catalog.error} />
      {coverage.data && catalog.data && (coverage.data.first_day && coverage.data.last_day
        // El enlace del correo (D113) solo dice qué informe: sus filtros se leen aquí.
        ? (!definition && params.get('vista') ? <OpenSaved company={company} id={params.get('vista')!} />
          : definition
          ? <ReportView key={opened} company={company} catalog={catalog.data} definition={definition}
                        first={coverage.data.first_day} last={coverage.data.last_day} />
          : <Start company={company} catalog={catalog.data} />)
        : <NoSales company={company} />)}
    </div>
  )
}

function OpenSaved({ company, id }: { company: Company, id: string }) {
  const api = useApi()
  const views = useQuery({ queryKey: ['saved-views', company.id], queryFn: () => api.listSavedViews(company.id) })
  const view = views.data?.find((v) => v.id === id && v.screen === 'report')
  if (views.isPending) return <Loading shape="page" />
  if (!view) {
    return (
      <>
        <ErrorMessage error={views.error} />
        <p className="notice">{t('Ese informe ya no existe o ya no se comparte contigo.')}</p>
        <p><Link to={`/empresas/${company.id}/informes`}>{t('Ver todos los informes')}</Link></p>
      </>
    )
  }
  return <Navigate to={`?${new URLSearchParams({ ...view.params, vista: view.id })}`} replace />
}

function Start({ company, catalog }: { company: Company, catalog: ReportCatalog }) {
  const api = useApi()
  const views = useQuery({ queryKey: ['saved-views', company.id], queryFn: () => api.listSavedViews(company.id) })
  const saved = views.data?.filter((view) => view.screen === 'report') ?? []
  const open = (view: SavedView) => `?${new URLSearchParams({ ...view.params, vista: view.id })}`

  return (
    <div className="stack">
      <section aria-labelledby="ready-title">
        <h2 id="ready-title">{t('Informes ya hechos')}</h2>
        <ul className="reports-cards">
          {catalog.templates.map((template) => (
            <li key={template.id}>
              <Link className="card reports-card" to={`?${templateAddress(template)}`}>
                <span className="reports-card-name">{template.name}</span>
                <span className="muted small">{template.description}</span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
      <section aria-labelledby="saved-title">
        <h2 id="saved-title">{t('Tus informes guardados y los compartidos')}</h2>
        <ErrorMessage error={views.error} />
        {views.data && saved.length === 0 && (
          <p className="muted">{t('Todavía no hay ninguno. Abre uno ya hecho, cámbialo y guárdalo con un nombre.')}</p>
        )}
        <ul className="reports-cards">
          {saved.map((view) => (
            <li key={view.id}>
              <Link className="card reports-card" to={open(view)}>
                <span className="reports-card-name">{view.name}</span>
                <span className="muted small">
                  {view.mine ? (view.shared ? t('Tuyo, compartido con la empresa') : t('Solo lo ves tú'))
                    : t('Compartido por {name}', { name: view.owner_name })}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
