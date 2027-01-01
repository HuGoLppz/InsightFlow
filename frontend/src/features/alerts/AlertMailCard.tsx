/** Recibir por correo los avisos nuevos (D144). Cada miembro, lo suyo. */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { t } from '../../i18n'

export function AlertMailCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const key = ['alert-subscription', company.id]
  const subscription = useQuery({ queryKey: key, queryFn: () => api.getAlertSubscription(company.id) })
  const save = useMutation({
    mutationFn: (wanted: boolean) => api.saveAlertSubscription(company.id, wanted),
    onSuccess: (saved) => queryClient.setQueryData(key, saved),
  })
  const data = subscription.data
  // Sin correo en la instalación, o en la cuenta compartida de una demo, no se ofrece.
  if (!data?.available) return null

  return (
    <section className="card stack-sm" aria-labelledby="alert-mail-title">
      <h2 id="alert-mail-title" className="card-title">{t('Recibirlos por correo')}</h2>
      <label className="check">
        <input type="checkbox" checked={data.subscribed} disabled={save.isPending}
               onChange={(e) => save.mutate(e.target.checked)} />
        <span>{t('Enviarme los avisos nuevos a {email}', { email: data.email })}</span>
      </label>
      <p className="muted small">{t('Solo cuando hay alguno nuevo, y juntos en un correo. Cada correo trae un enlace para dejar de recibirlos.')}</p>
      <ErrorMessage error={save.error} />
      {save.isSuccess && (
        <p role="status" className="notice">{data.subscribed ? t('Los recibirás a partir de ahora.') : t('Ya no los recibirás.')}</p>
      )}
    </section>
  )
}
