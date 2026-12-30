/**
 * Los filtros que van en la dirección y pasan de una pantalla a otra: el periodo, con qué se
 * compara y el lugar (D125). Y qué admite cada pantalla: la que no admite uno no lo usa ni lo
 * borra, y al volver a otra que sí, sigue puesto.
 */

import { DIMENSIONS } from '../origins/dimensions'

type Kind = 'period' | 'compare' | 'place'

export const COMPARE_PARAMS = ['comparar', 'comparar_desde', 'comparar_hasta']
export const PLACE_PARAMS = ['pais', 'region', ...DIMENSIONS.map(({ param }) => param)]

const PARAMS: Record<Kind, string[]> = {
  period: ['periodo', 'desde', 'hasta'], compare: COMPARE_PARAMS, place: PLACE_PARAMS,
}

const SCREENS: Record<string, Kind[]> = {
  '': ['period', 'compare', 'place'],
  '/productos': ['period', 'compare', 'place'],
  '/clientes': ['period', 'compare', 'place'],
  '/ventas/tiendas': ['period', 'compare'],
  '/ventas/paises': ['period', 'compare'],
  '/ventas/horarios': ['period', 'place'],
  '/ventas/devoluciones': ['period', 'place'],
}

/** Los nombres, en la dirección, de los filtros que admite una pantalla. */
export function paramsOf(path: string): string[] {
  return (SCREENS[path] ?? []).flatMap((kind) => PARAMS[kind])
}
