/**
 * La dirección de la ficha de un cliente (D73). Lleva el periodo de «Clientes», que es el
 * de su segmento, y el lugar: la ficha se abre con toda su historia, y el segmento no cambia.
 * Van como están en la dirección: «Este mes» o «Últimos 30 días» no pasan a fechas fijas.
 */

import { useSearchParams } from 'react-router'
import type { Company } from '../../api/types'
import { PLACE_PARAMS } from '../filters/keys'

// La vista y el grupo de «Clientes»: al volver de una ficha se está donde se estaba.
const NAMES = ['ver', 'grupo', 'periodo', 'desde', 'hasta', ...PLACE_PARAMS]

function carried(params: URLSearchParams): URLSearchParams {
  return new URLSearchParams(NAMES.flatMap((name) => {
    const value = params.get(name)
    return value ? [[name, value]] : []
  }))
}

/** Desde «Clientes», la ficha de cada uno. */
export function useCustomerPath(company: Company): (customer: string, currency: string) => string {
  const [address] = useSearchParams()
  return (customer, currency) => {
    const params = carried(address)
    params.set('cliente', customer)
    params.set('moneda', currency)
    return `/empresas/${company.id}/clientes/ficha?${params}`
  }
}

/** Desde la ficha, «Clientes» con el periodo y el lugar de los que se venía. */
export function customersPath(company: Company, address: URLSearchParams): string {
  const search = carried(address).toString()
  return `/empresas/${company.id}/clientes${search && `?${search}`}`
}
