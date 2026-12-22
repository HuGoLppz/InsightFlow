/** El país y la región elegidos en un análisis (D67). Van en la dirección, para poder enlazarlos. */

import { useSearchParams } from 'react-router'
import type { Scope } from '../../api/client'

export type { Scope }

/** Claves de la API (`key` de GET …/countries y …/regions). Sin país no hay región. */
export type Place = Pick<Scope, 'country' | 'region'>

export function usePlace(): [Place, (place: Place) => void] {
  const [params, setParams] = useSearchParams()
  const country = params.get('pais') || undefined
  const region = country && (params.get('region') || undefined)

  function choose(place: Place) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.delete('pais')
      next.delete('region')
      if (place.country) next.set('pais', place.country)
      if (place.country && place.region) next.set('region', place.region)
      return next
    })
  }
  return [{ country, region }, choose]
}

export function noSalesMessage(place: Place): string {
  return place.country ? 'No hay ventas confirmadas de este lugar en el periodo.'
    : 'No hay ventas confirmadas en este periodo.'
}
