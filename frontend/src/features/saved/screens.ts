/**
 * Las pantallas que se pueden guardar (D103) y los filtros de la dirección de cada una: la
 * misma lista que comprueba la API.
 */

import type { ViewScreen } from '../../api/types'
import { DIMENSIONS } from '../origins/dimensions'

const COMMON = ['pais', 'region', ...DIMENSIONS.map(({ param }) => param)]

export const SCREENS: Record<ViewScreen, { path: string, label: string, params: string[] }> = {
  panel: { path: '', label: 'Panel general', params: [...COMMON, 'comparar', 'comparar_desde', 'comparar_hasta'] },
  products: { path: '/productos', label: 'Productos', params: [...COMMON, 'ver', 'orden', 'producto', 'nombre', 'moneda'] },
  countries: { path: '/paises', label: 'Países', params: [...COMMON, 'ver', 'orden'] },
  origins: { path: '/tiendas', label: 'Tiendas, marcas y pagos', params: [...COMMON, 'ver', 'orden'] },
  returns: { path: '/devoluciones', label: 'Devoluciones', params: [...COMMON, 'ver', 'orden', 'orden_categorias'] },
  customers: { path: '/clientes', label: 'Clientes', params: [...COMMON, 'orden'] },
  schedule: { path: '/horarios', label: 'Horarios', params: [...COMMON] },
  report: { path: '/informes', label: 'Informe a medida', params: [...COMMON, 'agrupar', 'columnas', 'orden', 'filas'] },
}
