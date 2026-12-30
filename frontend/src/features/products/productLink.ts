import type { Company } from '../../api/types'
import { useScreenLink } from '../filters/kept'

/**
 * La dirección de la ficha de un producto, con toda su historia, como desde el buscador (D87): lo
 * que alguien ha dejado de pedir puede no tener ventas en el periodo puesto.
 */
export function useProductLink(company: Company) {
  const link = useScreenLink(company)
  return (code: string, name: string | null, currency: string) => link('/productos', {
    periodo: 'all', ver: 'productos', producto: code, ...(name ? { nombre: name } : {}), moneda: currency,
  })
}
