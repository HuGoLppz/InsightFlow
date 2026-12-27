/**
 * Comparación con otras tiendas (D115). Apagada de serie: la activa el propietario eligiendo su
 * sector. El backend calcula las cifras y solo da las del grupo si hay 10 empresas o más.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Benchmark, Company, MetricComparison } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { formatAmount, formatPercent } from '../../format'
import { canManageMembers } from '../../permissions'
import { longLabel } from '../panel/chartLabels'
import './Benchmark.css'
import { t } from '../../i18n'

const quarters = () => [
  t('En el cuarto más bajo'), t('Por debajo de la mitad'), t('Por encima de la mitad'), t('En el cuarto más alto'),
]

export function BenchmarkCard({ company }: { company: Company }) {
  const api = useApi()
  const benchmark = useQuery({
    queryKey: ['benchmark', company.id],
    queryFn: () => api.getBenchmark(company.id),
  })
  const data = benchmark.data
  const owner = canManageMembers(company)
  // Quien no la puede activar solo tiene algo que ver si la empresa participa.
  if (!owner && !data?.sector) return null
  return (
    <SplitCard titleId="benchmark" title={t('Comparación con otras tiendas')}
               description={t('Cuatro cifras de tu tienda frente a las de otras de tu sector, sin nombres. Está apagada si no la activas.')}>
      <ErrorMessage error={benchmark.error} />
      {data && owner && <SectorForm company={company} data={data} />}
      {data?.sector && <Results data={data} />}
    </SplitCard>
  )
}

function SectorForm({ company, data }: { company: Company, data: Benchmark }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [sector, setSector] = useState(data.sector ?? '')
  const save = useMutation({
    mutationFn: () => api.setBenchmarkSector(company.id, sector || null),
    onSuccess: (updated) => queryClient.setQueryData(['benchmark', company.id], updated),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate()
  }

  return (
    <form onSubmit={submit} className="stack">
      <p className="small">
        {t('Si participas, una vez al mes se usan cuatro cifras de tu mes anterior (importe medio por pedido, repetición a 90 días, tasa de devolución y crecimiento frente al año anterior) para calcular las de tu sector. Nunca se usan ni se enseñan tus ventas totales, tus productos ni tus clientes. Un grupo solo se calcula con 10 tiendas o más. Puedes salir cuando quieras; entrar o salir cuenta desde el cálculo siguiente.')}
      </p>
      <div className="field">
        <label htmlFor="benchmark-sector">{t('Tu sector')}</label>
        <select id="benchmark-sector" className="select" value={sector}
                onChange={(e) => { setSector(e.target.value); save.reset() }}>
          <option value="">{t('No participar')}</option>
          {data.sectors.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
        </select>
      </div>
      <ErrorMessage error={save.error} />
      {save.isSuccess && <p role="status" className="notice">{t('Cambios guardados.')}</p>}
      <div>
        <button type="submit" className="btn btn-primary"
                disabled={sector === (data.sector ?? '') || save.isPending}>
          {t('Guardar')}
        </button>
      </div>
    </form>
  )
}

function Results({ data }: { data: Benchmark }) {
  if (!data.month) {
    return <p className="notice">{t('El primer cálculo aún no se ha hecho. Se hace una vez al mes.')}</p>
  }
  if (data.by_currency.length === 0) {
    return (
      <p className="notice">
        {t('No hay datos de tu tienda que cubran entero {month}.', { month: longLabel(data.month, 'month') })}
      </p>
    )
  }
  return (
    <>
      <p className="muted small">
        {t('Cifras de {month}. «Cuarto bajo» y «cuarto alto» son los valores que dejan por debajo a una de cada cuatro tiendas y a tres de cada cuatro; «la mitad», a una de cada dos. Las del grupo van redondeadas.',
           { month: longLabel(data.month, 'month') })}
      </p>
      {data.by_currency.map(({ currency, metrics }) => (
        <div key={currency} className="table-wrap">
          <table className="table table-records records-wide">
            <caption className="visually-hidden">{t('Tu tienda y tu sector, en {currency}', { currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Cifra ({currency})', { currency })}</th>
                <th scope="col" className="num">{t('Tu tienda')}</th>
                <th scope="col" className="num">{t('Cuarto bajo')}</th>
                <th scope="col" className="num">{t('La mitad')}</th>
                <th scope="col" className="num">{t('Cuarto alto')}</th>
                <th scope="col">{t('Dónde quedas')}</th>
              </tr>
            </thead>
            <tbody>
              {metrics.map((metric) => <Row key={metric.metric} metric={metric} currency={currency} />)}
            </tbody>
          </table>
        </div>
      ))}
    </>
  )
}

function Row({ metric, currency }: { metric: MetricComparison, currency: string }) {
  const show = (value: string | null) => (value === null ? '—'
    : metric.money ? formatAmount(value, currency) : formatPercent(value))
  return (
    <tr>
      <td data-label={t('Cifra')}>
        {metric.label}
        <span className="muted small benchmark-definition">{metric.definition}</span>
      </td>
      <td data-label={t('Tu tienda')} className="num">{show(metric.own)}</td>
      <td data-label={t('Cuarto bajo')} className="num">{show(metric.p25)}</td>
      <td data-label={t('La mitad')} className="num">{show(metric.median)}</td>
      <td data-label={t('Cuarto alto')} className="num">{show(metric.p75)}</td>
      <td data-label={t('Dónde quedas')}>
        {metric.median === null ? t('Aún no hay bastantes tiendas para comparar')
          : metric.quarter === null ? t('No hay datos suficientes de tu tienda')
            : quarters()[metric.quarter - 1]}
      </td>
    </tr>
  )
}
