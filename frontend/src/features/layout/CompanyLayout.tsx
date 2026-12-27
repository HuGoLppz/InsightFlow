/**
 * La estructura de las pantallas de una empresa: la navegación, con la forma que pide el
 * tamaño de la pantalla, y la sección activa.
 */

import { useEffect, useRef, Fragment, useState } from 'react'
import { Link, Outlet, useLocation, useNavigate, useNavigationType, useParams } from 'react-router'
import type { Company } from '../../api/types'
import { ErrorBoundary } from '../../components/ErrorBoundary'
import { useScreen } from '../../components/useScreen'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { NotesCompany } from '../notes/context'
import { TrialNotice } from '../trial/TrialNotice'
import { PhoneBar, Rail, Sidebar } from './Navigation'
import { t } from '../../i18n'

const NAVIGATION = { desktop: Sidebar, tablet: Rail, phone: PhoneBar }

export function CompanyLayout({ companies }: { companies: Company[] }) {
  const { companyId } = useParams()
  const navigate = useNavigate()
  const { key: locationKey } = useLocation()
  const screen = useScreen()
  const company = companies.find((c) => c.id === companyId)
  useScrollToTop()
  // Abrir una vista guardada (D103) empieza la pantalla de nuevo, aunque ya se esté en ella. Se
  // recuerda la última: un filtro que se toca después no vuelve a montarla.
  const asked = (useLocation().state as { view?: number } | null)?.view
  const [openedView, setOpenedView] = useState(asked)
  if (asked !== undefined && asked !== openedView) setOpenedView(asked)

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

  function changeCompany() {
    localStorage.removeItem(SELECTED_COMPANY_KEY)
    navigate('/')
  }

  const Navigation = NAVIGATION[screen]
  return (
    <div className={`app app-${screen}`}>
      <a href="#contenido" className="skip-link">{t('Saltar al contenido')}</a>
      <Navigation company={company} base={`/empresas/${company.id}`} onChangeCompany={changeCompany} />

      {/* Siempre en el mismo sitio del árbol: al girar una tablet cambia la navegación, pero no
          se vuelve a montar la página ni se pierde lo escrito en ella. */}
      <main className="main" id="contenido" tabIndex={-1}>
        <div className="main-inner">
          <TrialNotice company={company} />
          <ErrorBoundary resetKey={locationKey}>
            <NotesCompany.Provider value={company}>
              <Fragment key={openedView}>
                <Outlet context={company} />
              </Fragment>
            </NotesCompany.Provider>
          </ErrorBoundary>
        </div>
      </main>
    </div>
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
