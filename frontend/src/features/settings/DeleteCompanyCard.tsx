/** Borrar la empresa, con 7 días para arrepentirse (D61). Solo el propietario. */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { PasswordConfirmDialog } from '../../components/PasswordConfirmDialog'
import { SplitCard } from '../../components/SplitCard'
import { canDownloadData } from '../../permissions'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { t, tx } from '../../i18n'

export function DeleteCompanyCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [asking, setAsking] = useState(false)
  const remove = useMutation({
    mutationFn: ({ password, name }: { password: string, name: string }) =>
      api.deleteCompany(company.id, password, name),
    onSuccess: () => {
      localStorage.removeItem(SELECTED_COMPANY_KEY)
      // Primero se sale de sus pantallas: así no piden datos de una empresa ya cerrada.
      navigate('/', { replace: true })
      queryClient.setQueryData<Company[]>(['companies'], (old) => old?.filter((c) => c.id !== company.id))
      queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[1] === company.id })
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
      void queryClient.invalidateQueries({ queryKey: ['company-deletions'] })
    },
  })

  return (
    <SplitCard titleId="delete-company" title={t('Borrar la empresa')}
               description={t('Se cierra para todos sus miembros al momento. Durante 7 días puedes recuperarla; después se borran sus ventas, archivos, perfiles y miembros.')}>
      <div>
        <button type="button" className="btn btn-danger" onClick={() => { remove.reset(); setAsking(true) }}>
          {t('Borrar la empresa…')}
        </button>
      </div>
      {asking && (
        <PasswordConfirmDialog title={t('¿Borrar «{name}»?', { name: company.name })} confirmLabel={t('Borrar la empresa')}
                               typeName={company.name} busy={remove.isPending} error={remove.error}
                               onCancel={() => setAsking(false)}
                               onConfirm={(password, name) => remove.mutate({ password, name })}>
          <p>
            {t('Nadie podrá entrar desde ahora. Tienes 7 días para recuperarla desde «Elige una empresa»; después no se podrá recuperar desde la aplicación.')}
          </p>
          {canDownloadData(company) && (
            <p>
              {tx('Antes, si quieres conservarlos, <a>descarga todos los datos</a>.', {
                a: (text) => <a href={api.dataDownloadUrl(company.id)} download>{text}</a>,
              })}
            </p>
          )}
        </PasswordConfirmDialog>
      )}
    </SplitCard>
  )
}
