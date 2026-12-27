/** Crear y borrar la empresa de ejemplo (D92), dejando al día la lista de empresas. */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'

export function useCreateExample(onCreated: (company: Company) => void) {
  const api = useApi()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: api.createExampleCompany,
    onSuccess: (company) => {
      // En la lista al momento, para poder entrar sin esperar a recargarla.
      queryClient.setQueryData<Company[]>(['companies'], (old = []) =>
        [...old.filter((c) => c.id !== company.id), company])
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
      onCreated(company)
    },
  })
}

/** Sale a «Elige una empresa» aunque se recuerde la abierta. */
export function useLeaveCompany() {
  const navigate = useNavigate()
  return () => {
    localStorage.removeItem(SELECTED_COMPANY_KEY)
    navigate('/', { replace: true })
  }
}

export function useDeleteExample(company: Company) {
  const api = useApi()
  const queryClient = useQueryClient()
  const leave = useLeaveCompany()
  return useMutation({
    mutationFn: () => api.deleteExampleCompany(company.id),
    onSuccess: () => {
      // Primero se sale de sus pantallas: así no piden datos de una empresa que ya no está.
      leave()
      queryClient.setQueryData<Company[]>(['companies'], (old) => old?.filter((c) => c.id !== company.id))
      queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[1] === company.id })
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
    },
  })
}
