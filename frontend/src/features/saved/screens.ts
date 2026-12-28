/**
 * Las pantallas que se pueden guardar (D103) y los filtros de la dirección de cada una: la
 * misma lista que comprueba la API.
 */

import type { ViewScreen } from '../../api/types'
import { DIMENSIONS } from '../origins/dimensions'
import { labels } from '../../i18n'

const COMMON = ['pais', 'region', ...DIMENSIONS.map(({ param }) => param)]

/** Con qué se compara: en el panel (D74), en las listas y en los informes (D120). */
const COMPARE = ['comparar', 'comparar_desde', 'comparar_hasta']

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
  panel: { path: '', get label() { return TITLES.panel }, params: [...COMMON, ...COMPARE] },
  products: { path: '/productos', get label() { return TITLES.products }, params: [...COMMON, ...COMPARE, 'ver', 'orden', 'producto', 'nombre', 'moneda'] },
  countries: { path: '/paises', get label() { return TITLES.countries }, params: [...COMMON, ...COMPARE, 'ver', 'orden'] },
  origins: { path: '/tiendas', get label() { return TITLES.origins }, params: [...COMMON, ...COMPARE, 'ver', 'orden'] },
  returns: { path: '/devoluciones', get label() { return TITLES.returns }, params: [...COMMON, 'ver', 'orden', 'orden_categorias'] },
  customers: { path: '/clientes', get label() { return TITLES.customers }, params: [...COMMON, ...COMPARE, 'orden'] },
  schedule: { path: '/horarios', get label() { return TITLES.schedule }, params: [...COMMON] },
  report: { path: '/informes', get label() { return TITLES.report }, params: [...COMMON, ...COMPARE, 'agrupar', 'columnas', 'orden', 'filas'] },
}
