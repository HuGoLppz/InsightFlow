/**
 * Las pantallas que se pueden guardar (D103) y los filtros de la dirección de cada una: la
 * misma lista que comprueba la API.
 */

import type { SavedView, ViewScreen } from '../../api/types'
import { COMPARE_PARAMS as COMPARE, PLACE_PARAMS as COMMON } from '../filters/keys'
import type { PeriodState } from '../panel/usePeriod'
import { labels } from '../../i18n'

const TITLES = labels({
  panel: 'Hoy',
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
  products: { path: '/productos', get label() { return TITLES.products }, params: [...COMMON, ...COMPARE, 'ver', 'orden', 'producto', 'modelo', 'categoria', 'nombre', 'moneda'] },
  countries: { path: '/ventas/paises', get label() { return TITLES.countries }, params: [...COMMON, ...COMPARE, 'ver', 'orden', 'elegido', 'nombre', 'moneda'] },
  origins: { path: '/ventas/tiendas', get label() { return TITLES.origins }, params: [...COMMON, ...COMPARE, 'ver', 'orden', 'elegido', 'nombre', 'moneda'] },
  returns: { path: '/ventas/devoluciones', get label() { return TITLES.returns }, params: [...COMMON, 'ver', 'orden', 'orden_categorias'] },
  customers: { path: '/clientes', get label() { return TITLES.customers }, params: [...COMMON, ...COMPARE, 'ver', 'grupo', 'orden'] },
  schedule: { path: '/ventas/horarios', get label() { return TITLES.schedule }, params: [...COMMON] },
  report: { path: '/informes', get label() { return TITLES.report }, params: [...COMMON, ...COMPARE, 'agrupar', 'columnas', 'orden', 'filas'] },
}

/** Los filtros que hay puestos, como irán en la dirección al abrir la vista. */
export function filtersOf(screen: ViewScreen, period: PeriodState, address: URLSearchParams): Record<string, string> {
  const params: Record<string, string> = {}
  for (const name of SCREENS[screen].params) {
    const value = address.get(name)
    if (value) params[name] = value
  }
  // Sin nada elegido se compara con lo de siempre, y así se guarda (D130). Un informe, con nada.
  if (screen !== 'report' && SCREENS[screen].params.includes('comparar')) params.comparar ??= 'auto'
  const { selection } = period
  if ('preset' in selection) params.periodo = selection.preset
  else Object.assign(params, { desde: selection.custom.from, hasta: selection.custom.to })
  return params
}

/** La dirección que abre una vista. */
export function viewAddress(company: { id: string }, { screen, params }: SavedView): string {
  const address = new URLSearchParams(params)
  if (params.comparar === 'auto') address.delete('comparar')
  // Las de antes de D130 no lo decían: el panel comparaba con el periodo anterior, y las listas, con nada.
  else if (!params.comparar && screen !== 'report' && SCREENS[screen].params.includes('comparar')) {
    address.set('comparar', screen === 'panel' ? 'anterior' : 'nada')
  }
  return `/empresas/${company.id}${SCREENS[screen].path}?${address}`
}
