/** Las empresas que el usuario ha mandado borrar y aún puede recuperar (D61). */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDateTime } from '../../format'
import { t } from '../../i18n'

export function PendingDeletions() {
  const api = useApi()
  const queryClient = useQueryClient()
  const pending = useQuery({ queryKey: ['company-deletions'], queryFn: api.listCompanyDeletions })
  const cancel = useMutation({
    mutationFn: api.cancelCompanyDeletion,
    onSettled: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: ['company-deletions'] }),
      queryClient.invalidateQueries({ queryKey: ['companies'] }),
    ]),
  })

  if (pending.isError) return <ErrorMessage error={pending.error} />
  if (!pending.data?.length) return <ErrorMessage error={cancel.error} />
  return (
    <section className="card picker-card stack" aria-labelledby="pending-deletions">
      <h2 id="pending-deletions" className="card-title">{t('Empresas que se van a borrar')}</h2>
      <ul className="company-list">
        {pending.data.map((company) => (
          <li key={company.company_id} className="pending-company" aria-label={company.name}>
            <span className="company-text">
              <span className="company-name">{company.name}</span>
              <span className="muted small">
                {t('Se borrará el {date}', { date: formatDateTime(company.delete_after, company.timezone) })}
              </span>
            </span>
            <button type="button" className="btn btn-secondary btn-sm" disabled={cancel.isPending}
                    aria-label={t('Recuperar {name}', { name: company.name })} onClick={() => cancel.mutate(company.company_id)}>
              {t('Recuperar')}
            </button>
          </li>
        ))}
      </ul>
      <ErrorMessage error={cancel.error} />
    </section>
  )
}
