/** Apuntarse o borrarse del informe por correo (D90). Cada miembro, lo suyo. */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, ReportFrequency } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { options, t } from '../../i18n'

const OPTIONS = options<{ id: ReportFrequency | 'never', label: string }, 'label'>([
  { id: 'never', label: 'No recibirlo' },
  { id: 'weekly', label: 'Cada semana' },
  { id: 'monthly', label: 'Cada mes' },
], 'label')

/** Según el día en que empieza la semana de la empresa (0 = lunes). */
const weekly = [
  () => t('El semanal resume la última semana completa, de lunes a domingo. El mensual, el último mes completo.'),
  () => t('El semanal resume la última semana completa, de martes a lunes. El mensual, el último mes completo.'),
  () => t('El semanal resume la última semana completa, de miércoles a martes. El mensual, el último mes completo.'),
  () => t('El semanal resume la última semana completa, de jueves a miércoles. El mensual, el último mes completo.'),
  () => t('El semanal resume la última semana completa, de viernes a jueves. El mensual, el último mes completo.'),
  () => t('El semanal resume la última semana completa, de sábado a viernes. El mensual, el último mes completo.'),
  () => t('El semanal resume la última semana completa, de domingo a sábado. El mensual, el último mes completo.'),
]

export function ReportMailCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const key = ['report-subscription', company.id]
  const subscription = useQuery({ queryKey: key, queryFn: () => api.getReportSubscription(company.id) })
  const save = useMutation({
    mutationFn: (frequency: ReportFrequency | null) => api.saveReportSubscription(company.id, frequency),
    onSuccess: (saved) => queryClient.setQueryData(key, saved),
  })
  const data = subscription.data
  // Sin correo en la instalación, o en la cuenta compartida de una demo, no se ofrece.
  if (!data?.available) return null

  return (
    <section className="card report-mail no-print" aria-labelledby="report-mail-title">
      <h2 id="report-mail-title" className="card-title">{t('Recibirlo por correo')}</h2>
      <SegmentedField label={t('Cada cuánto')} options={OPTIONS} value={data.frequency ?? 'never'}
                      onChange={(next) => save.mutate(next === 'never' ? null : next)} />
      <ul className="muted small">
        <li>{weekly[company.week_start]()}</li>
        <li>
          {t('Los datos llegan por archivos: el correo sale cuando llegan hasta el final del periodo. Si no, 3 días después (el mensual, 7) con lo que haya. Sin ventas en el periodo, no se manda.')}
        </li>
        <li>{t('Lleva las cifras principales y un enlace a este informe. Cada correo trae un enlace para dejar de recibirlo.')}</li>
      </ul>
      <ErrorMessage error={save.error} />
      {save.isSuccess && (
        <p role="status" className="notice">
          {data.frequency ? t('Lo recibirás en {email}.', { email: data.email }) : t('Ya no lo recibirás.')}
        </p>
      )}
    </section>
  )
}
