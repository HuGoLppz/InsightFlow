/**
 * La estructura de las pantallas de una empresa: barra lateral con la empresa y
 * las secciones, y la sección activa a la derecha.
 */

import { useEffect } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router'
import type { Company } from '../../api/types'
import { ErrorBoundary } from '../../components/ErrorBoundary'
import { BatchesIcon, BrandMark, CountriesIcon, CustomersIcon, ImportIcon, MembersIcon, PanelIcon, ProductsIcon, ReturnsIcon, SettingsIcon } from '../../components/icons'
import { ROLE_LABELS } from '../../labels'
import { canImport, canManageCompany } from '../../permissions'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { SessionMenu } from '../auth/SessionMenu'

export function CompanyLayout({ companies }: { companies: Company[] }) {
  const { companyId } = useParams()
  const navigate = useNavigate()
  const { key: locationKey } = useLocation()
  const company = companies.find((c) => c.id === companyId)

  // Se recuerda la empresa abierta; una que no es suya se olvida.
  useEffect(() => {
    if (company) localStorage.setItem(SELECTED_COMPANY_KEY, company.id)
    else if (localStorage.getItem(SELECTED_COMPANY_KEY) === companyId) {
      localStorage.removeItem(SELECTED_COMPANY_KEY)
    }
  }, [company, companyId])

  if (!company) {
    return (
      <div className="screen-message">
        <p>Esta empresa no existe o no tienes acceso a ella.</p>
        <Link to="/">Elegir otra empresa</Link>
      </div>
    )
  }

  function changeCompany() {
    localStorage.removeItem(SELECTED_COMPANY_KEY)
    navigate('/')
  }

  const base = `/empresas/${company.id}`
  return (
    <div className="app">
      <aside className="sidebar">
        <Link to={base} className="brand" aria-label="InsightFlow, panel general">
          <BrandMark />
          <span>InsightFlow</span>
        </Link>

        <div className="sidebar-company">
          <span className="sidebar-label">Empresa</span>
          <strong className="sidebar-company-name">{company.name}</strong>
          <span className="muted small">
            {ROLE_LABELS[company.role]} · {company.timezone}
          </span>
          <button type="button" className="btn btn-secondary btn-sm" onClick={changeCompany}>
            Cambiar de empresa
          </button>
        </div>

        <nav aria-label="Secciones" className="sidebar-nav">
          <NavLink to={base} end className="nav-link"><PanelIcon />Panel general</NavLink>
          <NavLink to={`${base}/productos`} className="nav-link"><ProductsIcon />Productos</NavLink>
          <NavLink to={`${base}/paises`} className="nav-link"><CountriesIcon />Países</NavLink>
          <NavLink to={`${base}/devoluciones`} className="nav-link"><ReturnsIcon />Devoluciones</NavLink>
          <NavLink to={`${base}/clientes`} className="nav-link"><CustomersIcon />Clientes</NavLink>
          <NavLink to={`${base}/cargas`} className="nav-link"><BatchesIcon />Cargas</NavLink>
          {canImport(company) && (
            <NavLink to={`${base}/importar`} className="nav-link"><ImportIcon />Importar</NavLink>
          )}
          {/* Todos: la lista solo la ve el propietario, pero salir de la empresa puede cualquiera. */}
          <NavLink to={`${base}/miembros`} className="nav-link"><MembersIcon />Miembros</NavLink>
          {canManageCompany(company) && (
            <NavLink to={`${base}/ajustes`} className="nav-link"><SettingsIcon />Ajustes</NavLink>
          )}
        </nav>

        <SessionMenu />
      </aside>

      <main className="main">
        <div className="main-inner">
          <ErrorBoundary resetKey={locationKey}>
            <Outlet context={company} />
          </ErrorBoundary>
        </div>
      </main>
    </div>
  )
}
