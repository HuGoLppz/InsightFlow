/** Si cualquiera puede crearse una cuenta en esta instalación (D94). */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'

/** Clave de la caché. No es de ningún usuario: `endSession` no la olvida. */
export const SIGNUP = ['signup'] as const

/** Mientras no se sabe, o si la API no responde, es que no: no se ofrece lo que quizá no funcione. */
export function useSignupOpen(): boolean {
  const api = useApi()
  const signup = useQuery({ queryKey: SIGNUP, queryFn: api.signupStatus, staleTime: Infinity, retry: false })
  return signup.data?.open ?? false
}
