/** Las secciones de una empresa que puede abrir quien ha entrado, por grupos. */

import type { ReactNode } from 'react'
import type { Company } from '../../api/types'
import {
  AlertsIcon, BatchesIcon, CountriesIcon, CustomersIcon, HelpIcon, ImportIcon, MembersIcon, PanelIcon, ProductsIcon, ReportIcon,
  ReturnsIcon, ScheduleIcon, SettingsIcon, StockIcon, StoresIcon, TaxIcon,
} from '../../components/icons'
import { canDeleteCompany, canImport, canManageCompany, canViewActivity } from '../../permissions'

export type Section = {
  /** Lo que va detrás de la dirección de la empresa; el panel es la propia empresa. */
  path: string
  label: string
  /** El nombre donde hay poco sitio: la columna de la tablet y la barra del móvil. */
  short?: string
  icon: ReactNode
}

export type SectionGroup = { title: string, sections: Section[] }

/** Las que en el móvil están siempre a mano; el resto se abre en «Más». */
const IN_BAR = ['', '/productos', '/clientes', '/devoluciones']

/** `hasOrigins`: si alguna venta trae tienda, vendedor, marca…; sin ello no hay su sección (D80, D105). */
export function sectionGroups(company: Company, hasOrigins = false): SectionGroup[] {
  return [
    {
      title: 'Análisis',
      sections: [
        { path: '', label: 'Panel general', short: 'Panel', icon: <PanelIcon /> },
        { path: '/avisos', label: 'Avisos', icon: <AlertsIcon /> },
        { path: '/productos', label: 'Productos', icon: <ProductsIcon /> },
        { path: '/existencias', label: 'Existencias', icon: <StockIcon /> },
        { path: '/paises', label: 'Países', icon: <CountriesIcon /> },
        ...(hasOrigins
          ? [{ path: '/tiendas', label: 'Tiendas, marcas y pagos', short: 'Tiendas', icon: <StoresIcon /> }] : []),
        { path: '/devoluciones', label: 'Devoluciones', icon: <ReturnsIcon /> },
        { path: '/clientes', label: 'Clientes', icon: <CustomersIcon /> },
        { path: '/horarios', label: 'Horarios', icon: <ScheduleIcon /> },
        { path: '/informe', label: 'Informe del mes', icon: <ReportIcon /> },
        { path: '/informes', label: 'Informes a medida', short: 'A medida', icon: <ReportIcon /> },
        { path: '/impuestos', label: 'Impuestos', icon: <TaxIcon /> },
      ],
    },
    {
      title: 'Datos',
      sections: [
        { path: '/cargas', label: 'Cargas', icon: <BatchesIcon /> },
        ...(canImport(company) ? [{ path: '/importar', label: 'Importar', icon: <ImportIcon /> }] : []),
      ],
    },
    {
      title: 'Empresa',
      sections: [
        // Todos: la lista solo la ve el propietario, pero salir de la empresa puede cualquiera.
        { path: '/miembros', label: 'Miembros', icon: <MembersIcon /> },
        // Al acabar la prueba ya no se cambian, pero ahí está borrar la empresa (D94).
        ...(canManageCompany(company) || canDeleteCompany(company) || canViewActivity(company) ? [{ path: '/ajustes', label: 'Ajustes', icon: <SettingsIcon /> }] : []),
        // Para todos los roles (D98). En el móvil sale en «Más», no en la barra.
        { path: '/ayuda', label: 'Ayuda', icon: <HelpIcon /> },
      ],
    },
  ]
}

/** Las mismas, repartidas entre la barra del móvil (en su orden) y «Más». */
export function phoneSections(company: Company, hasOrigins = false): { bar: Section[], more: Section[] } {
  const all = sectionGroups(company, hasOrigins).flatMap((group) => group.sections)
  return {
    bar: IN_BAR.flatMap((path) => all.filter((section) => section.path === path)),
    more: all.filter((section) => !IN_BAR.includes(section.path)),
  }
}
