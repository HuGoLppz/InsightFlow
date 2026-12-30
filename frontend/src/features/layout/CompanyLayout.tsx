/**
 * La estructura de las pantallas de una empresa: la navegación, con la forma que pide el
 * tamaño de la pantalla, y la sección activa.
 */

import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import { Link, Outlet, useLocation, useNavigate, useNavigationType, useParams } from 'react-router'
import type { Company } from '../../api/types'
import { Announce } from '../../components/announced'
import { ErrorBoundary } from '../../components/ErrorBoundary'
import { OfflineNotice } from '../../components/OfflineNotice'
import { useScreen } from '../../components/useScreen'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { NotesCompany } from '../notes/context'
import { TrialNotice } from '../trial/TrialNotice'
import { KeptFilters, useKeptFilters } from '../filters/kept'
import { useOriginValues } from '../origins/useOriginValues'
import { DesktopNav, PhoneNav, SubNav, TabletNav } from './Navigation'
import { mainSections, supportSections } from './sections'
import { t } from '../../i18n'

const NAVIGATION = { desktop: DesktopNav, tablet: TabletNav, phone: PhoneNav }

/** Dentro de una empresa, la barra del navegador del móvil sigue el color de la cabecera, en claro y en oscuro. */
function useBrowserColor() {
  useEffect(() => {
    const color = document.createElement('meta')
    color.name = 'theme-color'
    const dark = window.matchMedia('(prefers-color-scheme: dark)')
    const paint = () => { color.content = getComputedStyle(document.documentElement).getPropertyValue('--shell').trim() }
    paint()
    // El primero que vale es el que manda: va antes que los de la página.
    document.head.prepend(color)
    dark.addEventListener('change', paint)
    return () => {
      dark.removeEventListener('change', paint)
      color.remove()
    }
  }, [])
}

export function CompanyLayout({ companies }: { companies: Company[] }) {
  const { companyId } = useParams()
  const company = companies.find((c) => c.id === companyId)
  useScrollToTop()
  useBrowserColor()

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
        <p>{t('Esta empresa no existe o no tienes acceso a ella.')}</p>
        <Link to="/">{t('Elegir otra empresa')}</Link>
      </div>
    )
  }
  return <CompanyScreens company={company} />
}

function CompanyScreens({ company }: { company: Company }) {
  const navigate = useNavigate()
  const { key: locationKey, pathname, state } = useLocation()
  const screen = useScreen()
  const path = pathname.slice(`/empresas/${company.id}`.length).replace(/\/$/, '')
  const kept = useKeptFilters(company.id, path)
  const shown = useRef(pathname)
  const announce = useCallback((opened: string) => {
    const other = shown.current !== opened
    shown.current = opened
    return other
  }, [])
  const hasOrigins = (useOriginValues(company).data?.dimensions.length ?? 0) > 0
  // Abrir una vista guardada (D103) empieza la pantalla de nuevo, aunque ya se esté en ella. Se
  // recuerda la última: un filtro que se toca después no vuelve a montarla.
  const asked = (state as { view?: number } | null)?.view
  const [openedView, setOpenedView] = useState(asked)
  if (asked !== undefined && asked !== openedView) setOpenedView(asked)

  function changeCompany() {
    localStorage.removeItem(SELECTED_COMPANY_KEY)
    navigate('/')
  }

  const Navigation = NAVIGATION[screen]
  const sections = { company, path, main: mainSections(hasOrigins), support: supportSections(company) }
  return (
    <KeptFilters.Provider value={kept}>
      <div className={`app app-${screen}`}>
        <a href="#contenido" className="skip-link">{t('Saltar al contenido')}</a>
        <Navigation {...sections} onChangeCompany={changeCompany} />
        <SubNav {...sections} />

        {/* Siempre en el mismo sitio del árbol: al girar una tablet cambia la navegación, pero no
            se vuelve a montar la página ni se pierde lo escrito en ella. */}
        <main className="main" id="contenido" tabIndex={-1}>
          <OfflineNotice />
          <TrialNotice company={company} />
          <div className="main-inner">
            <ErrorBoundary resetKey={locationKey}>
              <NotesCompany.Provider value={company}>
                <Announce.Provider value={announce}>
                  <Fragment key={openedView}>
                    <Outlet context={company} />
                  </Fragment>
                </Announce.Provider>
              </NotesCompany.Provider>
            </ErrorBoundary>
          </div>
        </main>
      </div>
    </KeptFilters.Provider>
  )
}

/** Otra sección empieza por arriba. Al volver atrás no: el navegador deja la página donde estaba. */
function useScrollToTop() {
  const { pathname } = useLocation()
  const navigationType = useNavigationType()
  const shown = useRef(pathname)
  useEffect(() => {
    // Un filtro que va en la dirección también es una navegación, pero no otra sección.
    if (shown.current === pathname) return
    shown.current = pathname
    if (navigationType !== 'POP') document.documentElement.scrollTop = 0
  }, [pathname, navigationType])
}
