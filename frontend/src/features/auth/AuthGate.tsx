/**
 * Nada de la aplicación se muestra sin sesión (D33).
 *
 * Al abrir, pregunta a la API quién ha entrado. Sin sesión, muestra el login. Si
 * después cualquier petición responde 401 (la sesión caducó o se cerró al cambiar
 * la contraseña en otro sitio), se olvida todo lo cargado y se vuelve al login.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, type ReactNode } from 'react'
import { ApiError } from '../../api/client'
import { useApi } from '../../api/context'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { LoginPage } from './LoginPage'
import { endSession, ME, SessionContext } from './session'
import './Auth.css'

const isUnauthorized = (error: unknown) => error instanceof ApiError && error.status === 401

export function AuthGate({ children }: { children: ReactNode }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const me = useQuery({
    queryKey: ME,
    queryFn: async () => {
      try {
        return await api.me()
      } catch (error) {
        if (isUnauthorized(error)) return null
        throw error
      }
    },
    staleTime: Infinity,
  })

  useEffect(() => {
    const queries = queryClient.getQueryCache().subscribe((event) => {
      if (event.type === 'updated' && event.action.type === 'error'
          && event.query.queryKey[0] !== ME[0] && isUnauthorized(event.action.error)) {
        endSession(queryClient)
      }
    })
    const mutations = queryClient.getMutationCache().subscribe((event) => {
      if (event.type === 'updated' && event.action.type === 'error' && isUnauthorized(event.action.error)) {
        endSession(queryClient)
      }
    })
    return () => { queries(); mutations() }
  }, [queryClient])

  const logout = useMutation({
    mutationFn: api.logout,
    onSettled: () => {
      localStorage.removeItem(SELECTED_COMPANY_KEY)
      endSession(queryClient)
    },
  })

  const user = me.data
  const session = useMemo(
    () => (user ? { user, logout: () => logout.mutate(), loggingOut: logout.isPending } : null),
    [user, logout],
  )

  if (me.isPending) return <p className="screen-message muted">Cargando…</p>
  if (me.isError) return <div className="screen-message"><ErrorMessage error={me.error} /></div>
  if (!session) return <LoginPage onLoggedIn={(loggedIn) => endSession(queryClient, loggedIn)} />
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>
}
