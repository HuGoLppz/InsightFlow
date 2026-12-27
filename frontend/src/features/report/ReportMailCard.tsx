/** Apuntarse o borrarse del informe por correo (D90). Cada miembro, lo suyo. */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, ReportFrequency } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'

const OPTIONS: { id: ReportFrequency | 'never', label: string }[] = [
  { id: 'never', label: 'No recibirlo' },
  { id: 'weekly', label: 'Cada semana' },
  { id: 'monthly', label: 'Cada mes' },
]

/** La semana de la empresa, según el día en que empieza (0 = lunes, D114). */
const WEEKS = ['de lunes a domingo', 'de martes a lunes', 'de miércoles a martes', 'de jueves a miércoles',
               'de viernes a jueves', 'de sábado a viernes', 'de domingo a sábado']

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
      <h2 id="report-mail-title" className="card-title">Recibirlo por correo</h2>
      <SegmentedField label="Cada cuánto" options={OPTIONS} value={data.frequency ?? 'never'}
                      onChange={(next) => save.mutate(next === 'never' ? null : next)} />
      <ul className="muted small">
        <li>El semanal resume la última semana completa, {WEEKS[company.week_start]}. El mensual, el último mes completo.</li>
        <li>
          Los datos llegan por archivos: el correo sale cuando llegan hasta el final del periodo. Si no,
          3 días después (el mensual, 7) con lo que haya. Sin ventas en el periodo, no se manda.
        </li>
        <li>Lleva las cifras principales y un enlace a este informe. Cada correo trae un enlace para dejar de recibirlo.</li>
      </ul>
      <ErrorMessage error={save.error} />
      {save.isSuccess && (
        <p role="status" className="notice">
          {data.frequency ? `Lo recibirás en ${data.email}.` : 'Ya no lo recibirás.'}
        </p>
      )}
    </section>
  )
}
