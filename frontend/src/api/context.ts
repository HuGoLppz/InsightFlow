import { createContext, useContext } from 'react'
import type { Api } from './client'

/**
 * El cliente de la API, compartido por toda la aplicación. Va en un contexto,
 * y no en un módulo global, para que cada test use el suyo con un `fetch` falso.
 * El proveedor está en ApiContext.tsx.
 */
export const ApiContext = createContext<Api | null>(null)

export function useApi(): Api {
  const api = useContext(ApiContext)
  if (!api) throw new Error('useApi necesita un ApiProvider por encima')    // i18n: no
  return api
}
