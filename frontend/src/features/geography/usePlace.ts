/**
 * A qué se limita un análisis: país y región (D67), tienda, canal, vendedor, proveedor,
 * marca y forma de pago (D80, D105 y D106). Van en la dirección, para poder enlazarlos.
 */

import { useSearchParams } from 'react-router'
import type { PlaceQuery, Scope } from '../../api/client'
import { DIMENSIONS } from '../origins/dimensions'
import { t } from '../../i18n'

export type { Scope }

/** Claves de la API (`key` de GET …/countries, …/regions y …/origins/values). Sin país no hay región. */
export type Place = PlaceQuery

export function usePlace(): [Place, (place: Place) => void] {
  const [params, setParams] = useSearchParams()
  const place = placeFrom(params)

  function choose(next: Place) {
    setParams((old) => {
      const result = new URLSearchParams(old)
      for (const name of ['pais', 'region', ...DIMENSIONS.map((d) => d.param)]) result.delete(name)
      for (const [name, value] of new URLSearchParams(placeParams(next))) result.set(name, value)
      return result
    })
  }
  return [place, choose]
}

export function placeFrom(params: URLSearchParams): Place {
  const country = params.get('pais') || undefined
  const place: Place = { country, region: country && (params.get('region') || undefined) }
  for (const { id, param } of DIMENSIONS) place[id] = params.get(param) || undefined
  return place
}

/** Lo elegido, como va en la dirección de una página. */
export function placeParams(place: Place): [string, string][] {
  const found: [string, string | undefined][] = [
    ['pais', place.country], ['region', place.country && place.region],
    ...DIMENSIONS.map(({ id, param }): [string, string | undefined] => [param, place[id]]),
  ]
  return found.filter((pair): pair is [string, string] => Boolean(pair[1]))
}

/** Lo que filtra de un alcance, sin sus fechas. */
export function placeOf({ country, region, store, channel, seller, supplier, brand, payment_method }: Place): Place {
  return { country, region, store, channel, seller, supplier, brand, payment_method }
}

export function noSalesMessage(place: Place): string {
  if (DIMENSIONS.some(({ id }) => place[id])) return t('No hay ventas confirmadas con estos filtros en el periodo.')
  return place.country ? t('No hay ventas confirmadas de este lugar en el periodo.')
    : t('No hay ventas confirmadas en este periodo.')
}
