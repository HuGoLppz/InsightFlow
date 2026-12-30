/**
 * La tienda, el país o la región elegida en «Ventas», en la dirección, como en «Productos» (D132):
 * en el ordenador se ve al lado de la lista; en el resto, en su propia página.
 */

import { useSearchParams } from 'react-router'
import { useScreen } from '../../components/useScreen'

const OWN = ['elegido', 'nombre', 'moneda']

export type Chosen = { key: string, name: string, currency: string }

export function useChosen() {
  const [params] = useSearchParams()
  const wide = useScreen() === 'desktop'
  const [key, name, currency] = OWN.map((own) => params.get(own))
  const chosen: Chosen | null = key && currency ? { key, name: name ?? key.replace(/^label:/, ''), currency } : null

  function address(own: Record<string, string>): string {
    const next = new URLSearchParams(params)
    OWN.forEach((one) => next.delete(one))
    for (const [one, value] of Object.entries(own)) next.set(one, value)
    return `?${next}`
  }

  return {
    chosen,
    /** Lo elegido, si va en su propia página. */
    alone: wide ? null : chosen,
    to: ({ key: elegido, name: nombre, currency: moneda }: Chosen) => address({ elegido, nombre, moneda }),
    list: address({}),
  }
}

/** Al cambiar de vista, lo elegido y el orden de la otra ya no valen. */
export function withoutChosen(params: URLSearchParams): URLSearchParams {
  const next = new URLSearchParams(params)
  for (const name of [...OWN, 'orden']) next.delete(name)
  return next
}
