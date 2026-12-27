/**
 * Direcciones de la aplicación:
 *
 *   /                           elegir o crear una empresa (tarea 4.1)
 *   /empresas/:id               panel general (tarea 4.4)
 *   /empresas/:id/tiendas      ventas por tienda, vendedor, marca… (D80 y D105)
 *   /empresas/:id/existencias   lo que hay, lo parado y lo que se acaba (D102)
 *   /empresas/:id/informe       el informe mensual, para imprimir, con ?mes= (D90)
 *   /empresas/:id/informes      informes a medida: unos ya hechos y los guardados (D99)
 *   /empresas/:id/impuestos     resumen de impuestos para la gestoría (D101)
 *   /empresas/:id/devoluciones  devoluciones, anulaciones y descuentos (D78)
 *   /empresas/:id/clientes      RFM y segmentos de clientes (tarea 5.5)
 *   /empresas/:id/clientes/ficha  un cliente, con ?cliente=&moneda= (D73)
 *   /empresas/:id/cuadrar       comparar con el total del programa de la tienda (D91)
 *   /empresas/:id/importar      asistente de importación (tarea 4.2)
 *   /empresas/:id/cargas        historial de cargas (tarea 4.3)
 *   /empresas/:id/cargas/:carga una carga: revisarla, confirmarla, descartarla o revertirla
 *   /empresas/:id/miembros      miembros de la empresa y salir de ella (D45, D46)
 *
 * La última empresa abierta se recuerda en el navegador (localStorage), y «/»
 * lleva a ella. Solo es una comodidad: la API comprueba en cada petición que el
 * usuario tiene acceso.
 */

import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useOutletContext } from 'react-router'
import { useApi } from './api/context'
import type { Company } from './api/types'
import { ErrorMessage } from './components/ErrorMessage'
import { BatchHistory } from './features/batches/BatchHistory'
import { BatchPage } from './features/batches/BatchPage'
import { CompanyPicker } from './features/companies/CompanyPicker'
import { CustomerPage } from './features/customers/CustomerPage'
import { CustomersPage } from './features/customers/CustomersPage'
import { MembersPage } from './features/members/MembersPage'
import { CountriesPage } from './features/geography/CountriesPage'
import { OriginsPage } from './features/origins/OriginsPage'
import { ProductsPage } from './features/products/ProductsPage'
import { ReconciliationPage } from './features/reconciliation/ReconciliationPage'
import { ReportPage } from './features/report/ReportPage'
import { ReportsPage } from './features/reports/ReportsPage'
import { ReturnsPage } from './features/returns/ReturnsPage'
import { SchedulePage } from './features/schedule/SchedulePage'
import { OrderPage } from './features/search/OrderPage'
import { SettingsPage } from './features/settings/SettingsPage'
import { AlertsPage } from './features/alerts/AlertsPage'
import { StockPage } from './features/stock/StockPage'
import { ImportWizard } from './features/imports/ImportWizard'
import { CompanyLayout } from './features/layout/CompanyLayout'
import { PanelPage } from './features/panel/PanelPage'
import './features/layout/Layout.css'
import { TaxesPage } from './features/taxes/TaxesPage'
import { HelpPage } from './features/help/HelpPage'
import { ROLE_LABELS } from './labels'
import { canImport, trialEnded } from './permissions'
import { SELECTED_COMPANY_KEY } from './selectedCompany'
import { t } from './i18n'

export { SELECTED_COMPANY_KEY }

type Props = {
  /** Cada cuánto se consulta el estado de una carga en proceso (los tests lo acortan). */
  pollMs?: number
}

export default function App({ pollMs = 1500 }: Props) {
  const api = useApi()
  const companies = useQuery({ queryKey: ['companies'], queryFn: api.listCompanies })

  if (companies.isPending) return <p className="screen-message muted">{t('Cargando empresas…')}</p>
  // Si solo falla al refrescarse, se sigue con las que hay: aquí dentro puede haber un
  // perfil a medio escribir.
  if (companies.data === undefined) {
    return <div className="screen-message"><ErrorMessage error={companies.error} /></div>
  }
  return (
    <Routes>
      <Route path="/" element={<ChooseCompany companies={companies.data} />} />
      <Route path="/empresas/:companyId" element={<CompanyLayout companies={companies.data} />}>
        <Route index element={<PanelRoute />} />
        <Route path="informe" element={<ReportRoute />} />
        <Route path="informes" element={<CustomReportsRoute />} />
        <Route path="impuestos" element={<TaxesRoute />} />
        <Route path="productos" element={<ProductsRoute />} />
        <Route path="existencias" element={<StockRoute />} />
        <Route path="paises" element={<CountriesRoute />} />
        <Route path="tiendas" element={<OriginsRoute />} />
        <Route path="devoluciones" element={<ReturnsRoute />} />
        <Route path="clientes" element={<CustomersRoute />} />
        <Route path="horarios" element={<ScheduleRoute />} />
        <Route path="avisos" element={<AlertsRoute />} />
        <Route path="clientes/ficha" element={<CustomerRoute />} />
        <Route path="cuadrar" element={<ReconciliationRoute />} />
        <Route path="pedido" element={<OrderRoute />} />
        <Route path="importar" element={<ImportRoute />} />
        <Route path="cargas" element={<HistoryRoute />} />
        <Route path="cargas/:batchId" element={<BatchRoute pollMs={pollMs} />} />
        <Route path="miembros" element={<MembersRoute />} />
        <Route path="ajustes" element={<SettingsRoute />} />
        <Route path="ayuda" element={<HelpPage />} />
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

function ReportRoute() {
  return <ReportPage company={useOutletContext<Company>()} />
}

function CustomReportsRoute() {
  return <ReportsPage company={useOutletContext<Company>()} />
}

function TaxesRoute() {
  return <TaxesPage company={useOutletContext<Company>()} />
}

function ProductsRoute() {
  return <ProductsPage company={useOutletContext<Company>()} />
}

function StockRoute() {
  return <StockPage company={useOutletContext<Company>()} />
}

function CountriesRoute() {
  return <CountriesPage company={useOutletContext<Company>()} />
}

function OriginsRoute() {
  return <OriginsPage company={useOutletContext<Company>()} />
}

function AlertsRoute() {
  return <AlertsPage company={useOutletContext<Company>()} />
}

function ScheduleRoute() {
  return <SchedulePage company={useOutletContext<Company>()} />
}

function ReturnsRoute() {
  return <ReturnsPage company={useOutletContext<Company>()} />
}

function CustomersRoute() {
  return <CustomersPage company={useOutletContext<Company>()} />
}

function CustomerRoute() {
  return <CustomerPage company={useOutletContext<Company>()} />
}

function ReconciliationRoute() {
  return <ReconciliationPage company={useOutletContext<Company>()} />
}

function OrderRoute() {
  return <OrderPage company={useOutletContext<Company>()} />
}

function ImportRoute() {
  const company = useOutletContext<Company>()
  // Cada llegada a la dirección (también desde el menú estando ya aquí) empieza de cero.
  const { key } = useLocation()
  return (
    <>
      <header className="page-header">
        <h1>{t('Importar un archivo de ventas')}</h1>
        <p className="muted">
          {t('Los datos no cuentan en el panel hasta que revisas la carga y la confirmas.')}
        </p>
      </header>
      {company.is_example
        ? <p className="notice">{t('Es una empresa de ejemplo: crea la tuya para importar tus ventas.')}</p>
        : canImport(company)
        ? <ImportWizard key={key} company={company} />
        // Al acabar la prueba no es por el rol: lo explica el aviso de arriba (D94).
        : !trialEnded(company) && (
          <p className="notice">
            {t('Tu rol ({role}) no permite importar archivos.', { role: ROLE_LABELS[company.role] })}{' '}
            {company.role === 'analyst'
              ? t('El propietario puede permitir que los analistas importen, en «Miembros».')
              : t('Pide a un administrador de la empresa que lo haga.')}
          </p>
        )}
    </>
  )
}

function HistoryRoute() {
  return <BatchHistory company={useOutletContext<Company>()} />
}

function BatchRoute({ pollMs }: { pollMs: number }) {
  return <BatchPage company={useOutletContext<Company>()} pollMs={pollMs} />
}

function MembersRoute() {
  return <MembersPage company={useOutletContext<Company>()} />
}

function SettingsRoute() {
  return <SettingsPage company={useOutletContext<Company>()} />
}

function NotFound() {
  return (
    <div className="screen-message">
      <p>{t('Esta página no existe.')}</p>
      <Link to="/">{t('Ir al inicio')}</Link>
    </div>
  )
}
