/** Las secciones de una empresa que puede abrir quien ha entrado, por grupos. */

import type { ReactNode } from 'react'
import type { Company } from '../../api/types'
import {
  AlertsIcon, BatchesIcon, CountriesIcon, CustomersIcon, HelpIcon, ImportIcon, MembersIcon, PanelIcon, ProductsIcon, ReportIcon,
  ReturnsIcon, ScheduleIcon, SettingsIcon, StockIcon, StoresIcon, TaxIcon,
} from '../../components/icons'
import { canDeleteCompany, canImport, canManageCompany, canViewActivity } from '../../permissions'
import { t } from '../../i18n'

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
      title: t('Análisis'),
      sections: [
        { path: '', label: t('Panel general'), short: t('Panel'), icon: <PanelIcon /> },
        { path: '/avisos', label: t('Avisos'), icon: <AlertsIcon /> },
        { path: '/productos', label: t('Productos'), icon: <ProductsIcon /> },
        { path: '/existencias', label: t('Existencias'), icon: <StockIcon /> },
        { path: '/paises', label: t('Países'), icon: <CountriesIcon /> },
        ...(hasOrigins
          ? [{ path: '/tiendas', label: t('Tiendas, marcas y pagos'), short: t('Tiendas'), icon: <StoresIcon /> }] : []),
        { path: '/devoluciones', label: t('Devoluciones'), icon: <ReturnsIcon /> },
        { path: '/clientes', label: t('Clientes'), icon: <CustomersIcon /> },
        { path: '/horarios', label: t('Horarios'), icon: <ScheduleIcon /> },
        { path: '/informe', label: t('Informe del mes'), short: t('Informe del mes@@corto'), icon: <ReportIcon /> },
        { path: '/informes', label: t('Informes a medida'), short: t('A medida'), icon: <ReportIcon /> },
        { path: '/impuestos', label: t('Impuestos'), icon: <TaxIcon /> },
      ],
    },
    {
      title: t('Datos'),
      sections: [
        { path: '/cargas', label: t('Cargas'), icon: <BatchesIcon /> },
        ...(canImport(company) ? [{ path: '/importar', label: t('Importar'), icon: <ImportIcon /> }] : []),
      ],
    },
    {
      title: t('Empresa'),
      sections: [
        // Todos: la lista solo la ve el propietario, pero salir de la empresa puede cualquiera.
        { path: '/miembros', label: t('Miembros'), icon: <MembersIcon /> },
        // Al acabar la prueba ya no se cambian, pero ahí está borrar la empresa (D94).
        ...(canManageCompany(company) || canDeleteCompany(company) || canViewActivity(company) ? [{ path: '/ajustes', label: t('Ajustes'), icon: <SettingsIcon /> }] : []),
        // Para todos los roles (D98). En el móvil sale en «Más», no en la barra.
        { path: '/ayuda', label: t('Ayuda'), icon: <HelpIcon /> },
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
