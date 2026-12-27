/** La sesión abierta (D33): quién ha entrado y cómo salir. La da AuthGate. */

import type { QueryClient } from '@tanstack/react-query'
import { createContext, useContext } from 'react'
import type { CurrentUser, LoginAnswer, SecondStep } from '../../api/types'
import { SIGNUP } from './signup'

export type Session = {
  user: CurrentUser
  logout: () => void
  loggingOut: boolean
  /** No se ha podido cerrar: sigue abierta, y hay que decirlo. */
  logoutFailed: boolean
}

export const SessionContext = createContext<Session | null>(null)

/** La sesión abierta, o null fuera de AuthGate (en los tests de cada pantalla). */
export function useSession(): Session | null {
  return useContext(SessionContext)
}

/** Si es la cuenta compartida de una demo, que solo puede consultar (D66): la API rechaza lo demás. */
export function useIsShared(): boolean {
  return useSession()?.user.shared ?? false
}

/** Si, con la contraseña correcta, falta el código de la verificación en dos pasos (D95). */
export function needsSecondStep(answer: LoginAnswer): answer is SecondStep {
  return 'challenge' in answer
}

/** Clave de la caché para el usuario de la sesión: null si no hay sesión. */
export const ME = ['me'] as const

/**
 * Cambia de sesión: se olvida todo lo cargado con la anterior y queda `user`
 * (null: sin sesión, al login). Así nada de un usuario se ve con la sesión de otro.
 */
export function endSession(queryClient: QueryClient, user: CurrentUser | null = null) {
  const kept: unknown[] = [ME[0], SIGNUP[0]]
  queryClient.removeQueries({ predicate: (query) => !kept.includes(query.queryKey[0]) })
  queryClient.setQueryData(ME, user)
}
