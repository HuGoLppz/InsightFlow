/**
 * Lo elegido en «Productos» —un producto, un modelo o una categoría—, en la dirección (D132): se
 * puede guardar, enviar y volver atrás. En el ordenador se ve al lado de la lista; en el resto, en
 * su propia página.
 */

import { useSearchParams } from 'react-router'

const VIEW_OF = { producto: 'productos', modelo: 'modelos', categoria: 'categorias' } as const

export type PickKind = keyof typeof VIEW_OF
export type ProductsViewId = (typeof VIEW_OF)[PickKind] | 'parados'
export type Picked = { kind: PickKind, key: string, name: string | null, currency: string }

const KINDS = Object.keys(VIEW_OF) as PickKind[]
const OWN = [...KINDS, 'nombre', 'moneda']

export function usePicked() {
  const [params] = useSearchParams()
  const kind = KINDS.find((one) => params.get(one))
  const currency = params.get('moneda')
  const picked: Picked | null = kind && currency
    ? { kind, key: params.get(kind)!, name: params.get('nombre'), currency } : null

  function address(own: Record<string, string>, view?: ProductsViewId): string {
    const next = new URLSearchParams(params)
    OWN.forEach((name) => next.delete(name))
    // Cada vista tiene sus columnas: el orden de una no vale en otra.
    if (view && view !== (params.get('ver') ?? view)) next.delete('orden')
    if (view) next.set('ver', view)
    for (const [name, value] of Object.entries(own)) next.set(name, value)
    return `?${next}`
  }

  return {
    picked,
    /** El de una moneda y una clase, o nada. */
    of: (one: PickKind, inCurrency: string) =>
      (picked?.kind === one && picked.currency === inCurrency ? picked : null),
    to: (one: PickKind, key: string, name: string | null, inCurrency: string, view: ProductsViewId = VIEW_OF[one]) =>
      address({ [one]: key, ...(name ? { nombre: name } : {}), moneda: inCurrency }, view),
    /** La lista, sin nada elegido. */
    list: address({}, kind && !params.get('ver') ? VIEW_OF[kind] : undefined),
    view: (view: ProductsViewId) => address({}, view),
    viewOf: kind && VIEW_OF[kind],
  }
}
