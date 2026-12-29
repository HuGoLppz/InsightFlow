/**
 * Direcciones de la aplicación:
 *
 *   /                           elegir o crear una empresa (tarea 4.1)
 *   /empresas/:id                      «Hoy» (tarea 4.4); /avisos, lo que merece una mirada (D111)
 *   /empresas/:id/ventas/…             tiendas (D80 y D105), paises, horarios, devoluciones (D78)
 *   /empresas/:id/ventas/pedido        un pedido, con ?numero= (D87)
 *   /empresas/:id/productos            y /existencias: lo que hay, lo parado y lo que se acaba (D102)
 *   /empresas/:id/clientes             y /ficha: un cliente, con ?cliente=&moneda= (D73)
 *   /empresas/:id/informes             a medida: unos ya hechos y los guardados (D99)
 *   /empresas/:id/informes/mes         el informe mensual, para imprimir, con ?mes= (D90)
 *   /empresas/:id/informes/impuestos   resumen de impuestos para la gestoría (D101)
 *   /empresas/:id/datos/importar       asistente de importación (tarea 4.2)
 *   /empresas/:id/datos/cargas         historial de cargas, y /:carga para revisarla (tarea 4.3)
 *   /empresas/:id/datos/cuadrar        comparar con el total del programa de la tienda (D91)
 *   /empresas/:id/ajustes              y /objetivos, /archivos, /conexiones, /miembros y /copia (D134)
 *
 * Las direcciones de antes de T57 llevan a las nuevas: `MOVED`, en `layout/sections.tsx`.
 *
 * La última empresa abierta se recuerda en el navegador (localStorage), y «/»
 * lleva a ella. Solo es una comodidad: la API comprueba en cada petición que el
 * usuario tiene acceso.
 */

import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { generatePath, Link, Navigate, Route, Routes, useLocation, useNavigate, useOutletContext, useParams } from 'react-router'
import { useApi } from './api/context'
import type { Company } from './api/types'
import { ErrorMessage } from './components/ErrorMessage'
import { Loading } from './components/Loading'
import { PageHeader } from './components/PageHeader'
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
import { SettingsPage, type SettingsView } from './features/settings/SettingsPage'
import { AlertsPage } from './features/alerts/AlertsPage'
import { StockPage } from './features/stock/StockPage'
import { ImportWizard } from './features/imports/ImportWizard'
import { CompanyLayout } from './features/layout/CompanyLayout'
import { MOVED } from './features/layout/sections'
import { useOriginValues } from './features/origins/useOriginValues'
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
        <Route path="avisos" element={<AlertsRoute />} />
        <Route path="ventas" element={<SalesRoute />} />
        <Route path="ventas/tiendas" element={<OriginsRoute />} />
        <Route path="ventas/paises" element={<CountriesRoute />} />
        <Route path="ventas/horarios" element={<ScheduleRoute />} />
        <Route path="ventas/devoluciones" element={<ReturnsRoute />} />
        <Route path="ventas/pedido" element={<OrderRoute />} />
        <Route path="productos" element={<ProductsRoute />} />
        <Route path="productos/existencias" element={<StockRoute />} />
        <Route path="clientes" element={<CustomersRoute />} />
        <Route path="clientes/ficha" element={<CustomerRoute />} />
        <Route path="informes" element={<CustomReportsRoute />} />
        <Route path="informes/mes" element={<ReportRoute />} />
        <Route path="informes/impuestos" element={<TaxesRoute />} />
        <Route path="datos" element={<DataRoute />} />
        <Route path="datos/importar" element={<ImportRoute />} />
        <Route path="datos/cargas" element={<HistoryRoute />} />
        <Route path="datos/cargas/:batchId" element={<BatchRoute pollMs={pollMs} />} />
        <Route path="datos/cuadrar" element={<ReconciliationRoute />} />
        <Route path="ajustes" element={<SettingsRoute view="company" />} />
        <Route path="ajustes/objetivos" element={<SettingsRoute view="targets" />} />
        <Route path="ajustes/archivos" element={<SettingsRoute view="files" />} />
        <Route path="ajustes/conexiones" element={<SettingsRoute view="connections" />} />
        <Route path="ajustes/copia" element={<SettingsRoute view="copy" />} />
        <Route path="ajustes/miembros" element={<MembersRoute />} />
        <Route path="ayuda" element={<HelpPage />} />
        {Object.entries(MOVED).map(([from, to]) => <Route key={from} path={from} element={<Moved to={to} />} />)}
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

/** Una dirección de antes: a la nueva, con sus filtros y sin dejar la vieja en el historial. */
function Moved({ to }: { to: string }) {
  const { companyId, ...params } = useParams()
  const { search, hash, state } = useLocation()
  return <Navigate to={{ pathname: `/empresas/${companyId}/${generatePath(to, params)}`, search, hash }} state={state} replace />
}

/** «Ventas» y «Datos», a secas: su primera pantalla. */
function SalesRoute() {
  const values = useOriginValues(useOutletContext<Company>())
  const { search } = useLocation()
  if (values.isPending) return <Loading shape="page" />
  return <Navigate to={{ pathname: values.data?.dimensions.length ? 'tiendas' : 'paises', search }} replace />
}

function DataRoute() {
  return <Navigate to={canImport(useOutletContext<Company>()) ? 'importar' : 'cargas'} replace />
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
      <PageHeader title={t('Importar un archivo de ventas')}>
        <p>{t('Los datos no cuentan hasta que revisas la carga y la confirmas.')}</p>
      </PageHeader>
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

function SettingsRoute({ view }: { view: SettingsView }) {
  return <SettingsPage company={useOutletContext<Company>()} view={view} />
}

function NotFound() {
  return (
    <div className="screen-message">
      <p>{t('Esta página no existe.')}</p>
      <Link to="/">{t('Ir al inicio')}</Link>
    </div>
  )
}
