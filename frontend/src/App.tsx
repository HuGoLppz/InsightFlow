/**
 * Direcciones de la aplicación:
 *
 *   /                           elegir o crear una empresa (tarea 4.1)
 *   /empresas/:id               panel general (tarea 4.4)
 *   /empresas/:id/importar      asistente de importación (tarea 4.2)
 *
 * La última empresa abierta se recuerda en el navegador (localStorage), y «/»
 * lleva a ella. Solo es una comodidad: la API comprueba en cada petición que el
 * usuario tiene acceso.
 */

import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { Link, Navigate, Route, Routes, useNavigate, useOutletContext } from 'react-router'
import { useApi } from './api/context'
import type { Company } from './api/types'
import { ErrorMessage } from './components/ErrorMessage'
import { CompanyPicker } from './features/companies/CompanyPicker'
import { ImportWizard } from './features/imports/ImportWizard'
import { CompanyLayout } from './features/layout/CompanyLayout'
import { PanelPage } from './features/panel/PanelPage'
import './features/layout/Layout.css'
import { SELECTED_COMPANY_KEY } from './selectedCompany'

export { SELECTED_COMPANY_KEY }

export default function App() {
  const api = useApi()
  const companies = useQuery({ queryKey: ['companies'], queryFn: api.listCompanies })

  if (companies.isPending) return <p className="screen-message muted">Cargando empresas…</p>
  if (companies.isError) {
    return <div className="screen-message"><ErrorMessage error={companies.error} /></div>
  }
  return (
    <Routes>
      <Route path="/" element={<ChooseCompany companies={companies.data} />} />
      <Route path="/empresas/:companyId" element={<CompanyLayout companies={companies.data} />}>
        <Route index element={<PanelRoute />} />
        <Route path="importar" element={<ImportRoute />} />
      </Route>
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}

function ChooseCompany({ companies }: { companies: Company[] }) {
  const navigate = useNavigate()
  const rememberedId = localStorage.getItem(SELECTED_COMPANY_KEY)
  const remembered = companies.find((c) => c.id === rememberedId)
  const forgotten = rememberedId !== null && !remembered

  // La empresa recordada ya no está entre las suyas (borrada, o sin acceso): se olvida.
  useEffect(() => {
    if (forgotten) localStorage.removeItem(SELECTED_COMPANY_KEY)
  }, [forgotten])

  if (remembered) return <Navigate to={`/empresas/${remembered.id}`} replace />
  return <CompanyPicker companies={companies}
                        onCreated={(company) => navigate(`/empresas/${company.id}`)} />
}

function PanelRoute() {
  return <PanelPage company={useOutletContext<Company>()} />
}

function ImportRoute() {
  const company = useOutletContext<Company>()
  return (
    <>
      <header className="page-header">
        <h1>Importar un archivo de ventas</h1>
        <p className="muted">
          Los datos no cuentan en el panel hasta que revisas la carga y la confirmas.
        </p>
      </header>
      <ImportWizard company={company} />
    </>
  )
}

function NotFound() {
  return (
    <div className="screen-message">
      <p>Esta página no existe.</p>
      <Link to="/">Ir al inicio</Link>
    </div>
  )
}
