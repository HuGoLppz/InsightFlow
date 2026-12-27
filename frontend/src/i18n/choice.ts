/**
 * El idioma que elige la persona y el que tiene guardado su cuenta (D119).
 *
 * Con sesión manda el de la cuenta, en cualquier navegador. Si lo acaba de elegir antes de
 * entrar, o su cuenta aún no tiene ninguno, se guarda el que está viendo. La cuenta compartida
 * de la demo no guarda nada (D66): cada visitante, el suyo.
 */

import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect } from 'react'
import { useApi } from '../api/context'
import type { CurrentUser } from '../api/types'
import { ME } from '../features/auth/session'
import { language, setLanguage, type Language } from './index'

let chosenHere = false

/** Sin sesión: cambia lo que se ve. Al entrar, se guardará en la cuenta. */
export async function chooseLanguage(next: Language): Promise<void> {
  await setLanguage(next)
  chosenHere = true
}

/** Con sesión: lo guarda en la cuenta, lo cambia y vuelve a pedir lo que ya se había cargado,
 * que trae textos de la API en el idioma anterior. */
export function useSaveLanguage(user: CurrentUser): (next: Language) => Promise<void> {
  const api = useApi()
  const queryClient = useQueryClient()
  const { shared } = user
  return useCallback(async (next) => {
    if (!shared) await api.setLanguage(next)
    await setLanguage(next)
    void queryClient.invalidateQueries()
  }, [api, queryClient, shared])
}

/** Pone de acuerdo la cuenta y el navegador al entrar. */
export function useAccountLanguage(user: CurrentUser | null | undefined): void {
  const api = useApi()
  const queryClient = useQueryClient()
  const id = user?.id
  const saved = user?.language ?? null
  const shared = user?.shared ?? false
  useEffect(() => {
    if (id === undefined || shared) return
    if (saved !== null && !chosenHere) {
      if (saved !== language()) setLanguage(saved).catch(() => {})
      return
    }
    const now = language()
    const done = () => {
      chosenHere = false
      queryClient.setQueryData<CurrentUser | null>(ME, (me) => me && { ...me, language: now })
    }
    // Si no se puede guardar, se volverá a intentar la próxima vez que entre.
    if (saved === now) done()
    else api.setLanguage(now).then(done, () => {})
  }, [api, queryClient, id, saved, shared])
}
