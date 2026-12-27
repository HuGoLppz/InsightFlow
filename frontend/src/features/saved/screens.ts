/**
 * Las pantallas que se pueden guardar (D103) y los filtros de la dirección de cada una: la
 * misma lista que comprueba la API.
 */

import type { ViewScreen } from '../../api/types'
import { DIMENSIONS } from '../origins/dimensions'
import { labels } from '../../i18n'

const COMMON = ['pais', 'region', ...DIMENSIONS.map(({ param }) => param)]

const TITLES = labels({
  panel: 'Panel general',
  products: 'Productos',
  countries: 'Países',
  origins: 'Tiendas, marcas y pagos',
  returns: 'Devoluciones',
  customers: 'Clientes',
  schedule: 'Horarios',
  report: 'Informe a medida',
})

export const SCREENS: Record<ViewScreen, { path: string, label: string, params: string[] }> = {
  panel: { path: '', get label() { return TITLES.panel }, params: [...COMMON, 'comparar', 'comparar_desde', 'comparar_hasta'] },
  products: { path: '/productos', get label() { return TITLES.products }, params: [...COMMON, 'ver', 'orden', 'producto', 'nombre', 'moneda'] },
  countries: { path: '/paises', get label() { return TITLES.countries }, params: [...COMMON, 'ver', 'orden'] },
  origins: { path: '/tiendas', get label() { return TITLES.origins }, params: [...COMMON, 'ver', 'orden'] },
  returns: { path: '/devoluciones', get label() { return TITLES.returns }, params: [...COMMON, 'ver', 'orden', 'orden_categorias'] },
  customers: { path: '/clientes', get label() { return TITLES.customers }, params: [...COMMON, 'orden'] },
  schedule: { path: '/horarios', get label() { return TITLES.schedule }, params: [...COMMON] },
  report: { path: '/informes', get label() { return TITLES.report }, params: [...COMMON, 'agrupar', 'columnas', 'orden', 'filas'] },
}
