/** Borrar la propia cuenta (D62). Al terminar no queda sesión: se vuelve al login. */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import { PasswordConfirmDialog } from '../../components/PasswordConfirmDialog'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { endSession } from './session'
import { t } from '../../i18n'

export function DeleteAccountDialog({ onCancel }: { onCancel: () => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const remove = useMutation({
    mutationFn: api.deleteAccount,
    onSuccess: () => {
      localStorage.removeItem(SELECTED_COMPANY_KEY)
      endSession(queryClient)
    },
  })
  return (
    <PasswordConfirmDialog title={t('¿Borrar tu cuenta?')} confirmLabel={t('Borrar mi cuenta')} busy={remove.isPending}
                           error={remove.error} onCancel={onCancel}
                           onConfirm={(password) => remove.mutate(password)}>
      <p>
        {t('Perderás el acceso a todas tus empresas y no se puede deshacer. Las cargas que hiciste se quedan en cada empresa, sin tu nombre.')}
      </p>
      <p>{t('Si eres el único propietario de una empresa, antes haz propietario a otra persona o borra la empresa.')}</p>
    </PasswordConfirmDialog>
  )
}
