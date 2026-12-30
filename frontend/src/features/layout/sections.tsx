/**
 * Las secciones de una empresa (T57): cinco para mirar el negocio y tres de apoyo. Cada una
 * puede tener varias pantallas, que salen en una segunda fila.
 */

import type { ReactNode } from 'react'
import type { Company } from '../../api/types'
import {
  BatchesIcon, CustomersIcon, HelpIcon, PanelIcon, ProductsIcon, ReportIcon, SettingsIcon, StoresIcon,
} from '../../components/icons'
import {
  canDeleteCompany, canDownloadData, canImport, canManageAssistants, canManageCompany, canManageProfiles, canMergeCodes,
} from '../../permissions'
import { t } from '../../i18n'

export type Page = {
  path: string, label: string
  /** Otras palabras con que se busca. */
  also?: string
}

export type Section = {
  id: 'today' | 'sales' | 'products' | 'customers' | 'reports' | 'data' | 'settings' | 'help'
  label: string
  icon: ReactNode
  /** La primera es la que se abre desde el menú. */
  pages: Page[]
  /** Pantallas que son de la sección pero no salen en su segunda fila (una ficha, un pedido). */
  inner?: string[]
}

/** `hasOrigins`: si alguna venta trae tienda, vendedor, marca…; sin ello no hay su pantalla (D80, D105). */
export function mainSections(hasOrigins: boolean): Section[] {
  return [
    {
      id: 'today', label: t('Hoy'), icon: <PanelIcon />,
      pages: [{ path: '', label: t('Resumen') }, { path: '/avisos', label: t('Avisos') }],
    },
    {
      id: 'sales', label: t('Ventas'), icon: <StoresIcon />, inner: ['/ventas/tiendas', '/ventas/pedido'],
      pages: [
        ...(hasOrigins ? [{ path: '/ventas/tiendas', label: t('Tiendas, marcas y pagos') }] : []),
        { path: '/ventas/paises', label: t('Países') },
        { path: '/ventas/horarios', label: t('Horarios'), also: t('horas, días, semana') },
        { path: '/ventas/devoluciones', label: t('Devoluciones'), also: t('promociones, descuentos, cupones') },
      ],
    },
    {
      id: 'products', label: t('Productos'), icon: <ProductsIcon />,
      pages: [{ path: '/productos', label: t('Lo que se vende') }, { path: '/productos/existencias', label: t('Existencias'), also: t('stock, inventario, almacén') }],
    },
    { id: 'customers', label: t('Clientes'), icon: <CustomersIcon />, inner: ['/clientes/ficha'],
      pages: [{ path: '/clientes', label: t('Clientes') }] },
    {
      id: 'reports', label: t('Informes'), icon: <ReportIcon />,
      pages: [
        { path: '/informes/mes', label: t('Informe del mes'), also: t('PDF, imprimir, resumen') },
        { path: '/informes', label: t('Informes a medida') },
        { path: '/informes/impuestos', label: t('Impuestos'), also: t('IVA, facturas, gestoría') },
      ],
    },
  ]
}

export function supportSections(company: Company): Section[] {
  const manage = canManageCompany(company)
  return [
    {
      id: 'data', label: t('Datos'), icon: <BatchesIcon />, inner: ['/datos/importar'],
      pages: [
        ...(canImport(company) ? [{ path: '/datos/importar', label: t('Importar'), also: t('subir, archivo, Excel, CSV') }] : []),
        { path: '/datos/cargas', label: t('Cargas') },
        { path: '/datos/cuadrar', label: t('Cuadrar con tu programa'), also: t('caja, total, diferencia') },
      ],
    },
    {
      id: 'settings', label: t('Ajustes'), icon: <SettingsIcon />, inner: ['/ajustes'],
      pages: [
        ...(manage ? [{ path: '/ajustes', label: t('Empresa') }, { path: '/ajustes/objetivos', label: t('Objetivos') }] : []),
        ...(canManageProfiles(company) || canMergeCodes(company) ? [{ path: '/ajustes/archivos', label: t('Archivos') }] : []),
        ...((manage && !company.is_example) || canManageAssistants(company)
          ? [{ path: '/ajustes/conexiones', label: t('Conexiones') }] : []),
        // Todos: la lista solo la ve el propietario, pero salir de la empresa puede cualquiera.
        { path: '/ajustes/miembros', label: t('Miembros') },
        // También al acabar la prueba: ahí está borrar la empresa (D94).
        ...(canDownloadData(company) || canDeleteCompany(company) ? [{ path: '/ajustes/copia', label: t('Copia y borrado') }] : []),
      ],
    },
    { id: 'help', label: t('Ayuda'), icon: <HelpIcon />, pages: [{ path: '/ayuda', label: t('Ayuda') }] },
  ]
}

const holds = (section: Section, path: string) =>
  [...section.pages.map((page) => page.path), ...(section.inner ?? [])]
    .some((own) => path === own || (own !== '' && own !== '/informes' && path.startsWith(`${own}/`)))

/** La sección de una pantalla. `path` va sin la dirección de la empresa. */
export function sectionOf(sections: Section[], path: string): Section | undefined {
  return sections.find((section) => holds(section, path))
}

/** Dónde está ahora lo que tenía otra dirección hasta T57. Los correos ya enviados y los marcadores siguen valiendo. */
export const MOVED: Record<string, string> = {
  informe: 'informes/mes', impuestos: 'informes/impuestos', existencias: 'productos/existencias',
  paises: 'ventas/paises', tiendas: 'ventas/tiendas', horarios: 'ventas/horarios',
  devoluciones: 'ventas/devoluciones', pedido: 'ventas/pedido', cuadrar: 'datos/cuadrar',
  importar: 'datos/importar', cargas: 'datos/cargas', 'cargas/:batchId': 'datos/cargas/:batchId',
  miembros: 'ajustes/miembros',
}
