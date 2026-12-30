/**
 * Los filtros que siguen puestos al cambiar de pantalla (D125). Mandan los de la dirección;
 * aquí se recuerdan los que la pantalla abierta no admite, y se ponen en los enlaces a las
 * demás. Se guardan en la pestaña (sessionStorage), por empresa, para que aguanten al recargar.
 */

import { createContext, useContext, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router'
import { paramsOf, PLACE_PARAMS } from './keys'

export type Kept = Record<string, string>

/** Lo guardado. Sin nadie que lo dé (una pantalla suelta), vale lo que lleve la dirección. */
export const KeptFilters = createContext<Kept | null>(null)

/** Lo que queda guardado al estar en `path`, la pantalla sin la dirección de la empresa. */
export function keep(before: Kept, params: URLSearchParams, path: string): Kept {
  const names = paramsOf(path)
  // Un producto del buscador (D87) se abre con toda su historia: ese periodo es solo suyo.
  if (names.length === 0 || (params.has('producto') && params.get('periodo') === 'all')) return before
  const after = Object.fromEntries(Object.entries(before).filter(([name]) => !names.includes(name)))
  for (const name of names) {
    const value = params.get(name)
    if (value) after[name] = value
  }
  return after
}

const same = (a: Kept, b: Kept) => new URLSearchParams(a).toString() === new URLSearchParams(b).toString()

/** Lo guardado de una empresa, al día con la pantalla abierta. */
export function useKeptFilters(companyId: string, path: string): Kept {
  const [params] = useSearchParams()
  const [state, setState] = useState(() => ({ companyId, kept: read(companyId) }))
  const kept = keep(state.companyId === companyId ? state.kept : read(companyId), params, path)
  if (state.companyId !== companyId || !same(kept, state.kept)) setState({ companyId, kept })
  const text = JSON.stringify(kept)
  useEffect(() => {
    try {
      sessionStorage.setItem(storageKey(companyId), text)
    } catch {
      // Sin almacenamiento (una ventana privada), no aguantan al recargar.
    }
  }, [companyId, text])
  return kept
}

const storageKey = (companyId: string) => `insightflow.filters.${companyId}`

function read(companyId: string): Kept {
  try {
    const found: unknown = JSON.parse(sessionStorage.getItem(storageKey(companyId)) ?? '{}')
    return Object.fromEntries(Object.entries(found as object).filter(([, value]) => typeof value === 'string'))
  } catch {
    return {}
  }
}

/** El lugar que sigue puesto pero esta pantalla no admite, para decirlo. */
export function useIdlePlace(): Kept {
  const kept = useContext(KeptFilters) ?? {}
  return Object.fromEntries(Object.entries(kept).filter(([name]) => PLACE_PARAMS.includes(name)))
}

/** La dirección de una pantalla de la empresa, con los filtros puestos que admite y los de `own`. */
export function useScreenLink(company: { id: string }): (path: string, own?: Record<string, string>) => string {
  const provided = useContext(KeptFilters)
  const [params] = useSearchParams()
  const kept = provided ?? Object.fromEntries(params)
  return (path, own = {}) => {
    const result = new URLSearchParams()
    for (const name of paramsOf(path)) {
      // Unas fechas propias quitan el periodo guardado, y un país propio, la región.
      if ('desde' in own && ['periodo', 'desde', 'hasta'].includes(name)) continue
      if ('periodo' in own && ['desde', 'hasta'].includes(name)) continue
      if ('pais' in own && name === 'region') continue
      if (kept[name]) result.set(name, kept[name])
    }
    for (const [name, value] of Object.entries(own)) result.set(name, value)
    const search = result.toString()
    return `/empresas/${company.id}${path}${search && `?${search}`}`
  }
}
