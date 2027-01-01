/** Borrar los datos de un cliente que lo pide (D146). Propietario y administradores. */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { t } from '../../i18n'

export function EraseCustomer({ company, customer }: { company: Company, customer: string }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [asking, setAsking] = useState(false)
  const erase = useMutation({
    mutationFn: () => api.eraseCustomer(company.id, customer),
    onSuccess: () => {
      // Todo lo que lo nombraba ya no vale.
      queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[1] === company.id })
      void navigate(`/empresas/${company.id}/clientes`, { replace: true })
    },
  })

  return (
    <details className="disclosure">
      <summary>{t('Borrar los datos de este cliente')}</summary>
      <div className="stack-sm">
        <p className="muted small">
          {t('Para cuando un cliente pide que borres sus datos. Sus ventas se quedan, pero ya no dirán de quién son.')}
        </p>
        <div>
          <button type="button" className="btn btn-danger" onClick={() => { erase.reset(); setAsking(true) }}>
            {t('Borrar sus datos')}
          </button>
        </div>
      </div>
      {asking && (
        <ConfirmDialog title={t('¿Borrar los datos de «{customer}»?', { customer })} confirmLabel={t('Borrar sus datos')}
                       busy={erase.isPending} error={erase.error} onCancel={() => setAsking(false)}
                       onConfirm={() => erase.mutate()}>
          <p>{t('Se quitan su código, su nombre y su correo de todas sus ventas, y se borran los archivos originales donde aparece. No se puede deshacer.')}</p>
          <p>{t('Sigue en las copias de seguridad hasta que caduquen y en lo que ya se haya descargado. Si vuelves a importar un archivo suyo, o si tu tienda conectada lo envía otra vez, volverá a aparecer: bórralo también allí.')}</p>
        </ConfirmDialog>
      )}
    </details>
  )
}
