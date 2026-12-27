/** Recibir por correo el Excel de un informe guardado (D113). Cada persona, lo suyo. */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, ReportFrequency, SavedView } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { options, t } from '../../i18n'

const OPTIONS = options<{ id: ReportFrequency | 'never', label: string }, 'label'>([
  { id: 'never', label: 'No recibirlo' },
  { id: 'weekly', label: 'Cada semana' },
  { id: 'monthly', label: 'Cada mes' },
], 'label')

export function ReportMail({ company, view }: { company: Company, view: SavedView }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const key = ['report-downloads', company.id]
  const downloads = useQuery({ queryKey: key, queryFn: () => api.getReportDownloads(company.id) })
  const save = useMutation({
    mutationFn: (frequency: ReportFrequency | null) => api.saveReportDownload(company.id, view.id, frequency),
    onSuccess: (saved) => queryClient.setQueryData(key, saved),
  })
  const data = downloads.data
  if (!data) return <ErrorMessage error={downloads.error} />
  const current = data.items.find((item) => item.view_id === view.id)
  // Quien ya lo recibe puede dejarlo aunque ya no pueda programar otros.
  const offered = data.available || current !== undefined

  return (
    <section className="card reports-mail" aria-labelledby="reports-mail-title">
      <h3 id="reports-mail-title" className="card-title">{t('Recibirlo por correo')}</h3>
      {!data.available && <p className="muted small">{data.reason}</p>}
      {offered && (
        <>
          <SegmentedField label={t('Cada cuánto')} options={OPTIONS} value={current?.frequency ?? 'never'}
                          onChange={(next) => save.mutate(next === 'never' ? null : next)} />
          <ul className="muted small">
            <li>{t('Te llega el Excel del informe guardado, solo a tu dirección, con su periodo contado hasta el final de la última semana o mes completo.')}</li>
            <li>{t('Sale cuando los datos llegan hasta ese día. Si no, 3 días después (el mensual, 7). Sin ventas, no se manda.')}</li>
            <li>{t('Puedes recibir hasta {max} informes. Cada correo trae un enlace para dejar de recibirlo.', { max: data.max })}</li>
          </ul>
          {view.params.agrupar?.split(',').includes('customer') && (
            <p className="notice">{t('El archivo lleva los identificadores de tus clientes: piensa dónde guardas tu correo.')}</p>
          )}
        </>
      )}
      <ErrorMessage error={save.error} />
      {save.isSuccess && (
        <p role="status" className="notice">
          {current ? t('Lo recibirás en {email}.', { email: data.email }) : t('Ya no lo recibirás.')}
        </p>
      )}
    </section>
  )
}
