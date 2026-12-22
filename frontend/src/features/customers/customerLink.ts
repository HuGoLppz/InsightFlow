/**
 * La dirección de la ficha de un cliente (D73). Lleva el periodo de «Clientes», que es el
 * de su segmento, y el lugar: la ficha se abre con toda su historia, y el segmento no cambia.
 */

import type { Company } from '../../api/types'
import type { Period } from '../panel/period'
import type { Scope } from '../geography/usePlace'

const DAY = /^\d{4}-\d{2}-\d{2}$/

function inAddress(scope: Scope): URLSearchParams {
  const params = new URLSearchParams({ desde: scope.from, hasta: scope.to })
  if (scope.country) params.set('pais', scope.country)
  if (scope.country && scope.region) params.set('region', scope.region)
  return params
}

export function customerPath(company: Company, customer: string, currency: string, scope: Scope): string {
  const params = inAddress(scope)
  params.set('cliente', customer)
  params.set('moneda', currency)
  return `/empresas/${company.id}/clientes/ficha?${params}`
}

/** «Clientes» con el periodo y el lugar de los que se venía. */
export function customersPath(company: Company, scope: Scope): string {
  return `/empresas/${company.id}/clientes?${inAddress(scope)}`
}

/** El periodo de la dirección, o null si no lo lleva o no es válido. */
export function periodInAddress(params: URLSearchParams): Period | null {
  const from = params.get('desde') ?? ''
  const to = params.get('hasta') ?? ''
  return DAY.test(from) && DAY.test(to) && from <= to ? { from, to } : null
}
