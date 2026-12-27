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

const QUARTERS = [
  'En el cuarto más bajo', 'Por debajo de la mitad', 'Por encima de la mitad', 'En el cuarto más alto',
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
    <SplitCard titleId="benchmark" title="Comparación con otras tiendas"
               description="Cuatro cifras de tu tienda frente a las de otras de tu sector, sin nombres. Está apagada si no la activas.">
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
        Si participas, una vez al mes se usan cuatro cifras de tu mes anterior (importe medio por
        pedido, repetición a 90 días, tasa de devolución y crecimiento frente al año anterior) para
        calcular las de tu sector. Nunca se usan ni se enseñan tus ventas totales, tus productos ni
        tus clientes. Un grupo solo se calcula con 10 tiendas o más. Puedes salir cuando quieras;
        entrar o salir cuenta desde el cálculo siguiente.
      </p>
      <div className="field">
        <label htmlFor="benchmark-sector">Tu sector</label>
        <select id="benchmark-sector" className="select" value={sector}
                onChange={(e) => { setSector(e.target.value); save.reset() }}>
          <option value="">No participar</option>
          {data.sectors.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
        </select>
      </div>
      <ErrorMessage error={save.error} />
      {save.isSuccess && <p role="status" className="notice">Cambios guardados.</p>}
      <div>
        <button type="submit" className="btn btn-primary"
                disabled={sector === (data.sector ?? '') || save.isPending}>
          Guardar
        </button>
      </div>
    </form>
  )
}

function Results({ data }: { data: Benchmark }) {
  if (!data.month) {
    return <p className="notice">El primer cálculo aún no se ha hecho. Se hace una vez al mes.</p>
  }
  if (data.by_currency.length === 0) {
    return (
      <p className="notice">
        No hay datos de tu tienda que cubran entero {longLabel(data.month, 'month')}.
      </p>
    )
  }
  return (
    <>
      <p className="muted small">
        Cifras de {longLabel(data.month, 'month')}. «Cuarto bajo» y «cuarto alto» son los valores
        que dejan por debajo a una de cada cuatro tiendas y a tres de cada cuatro; «la mitad», a
        una de cada dos. Las del grupo van redondeadas.
      </p>
      {data.by_currency.map(({ currency, metrics }) => (
        <div key={currency} className="table-wrap">
          <table className="table table-records records-wide">
            <caption className="visually-hidden">Tu tienda y tu sector, en {currency}</caption>
            <thead>
              <tr>
                <th scope="col">Cifra ({currency})</th>
                <th scope="col" className="num">Tu tienda</th>
                <th scope="col" className="num">Cuarto bajo</th>
                <th scope="col" className="num">La mitad</th>
                <th scope="col" className="num">Cuarto alto</th>
                <th scope="col">Dónde quedas</th>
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
      <td data-label="Cifra">
        {metric.label}
        <span className="muted small benchmark-definition">{metric.definition}</span>
      </td>
      <td data-label="Tu tienda" className="num">{show(metric.own)}</td>
      <td data-label="Cuarto bajo" className="num">{show(metric.p25)}</td>
      <td data-label="La mitad" className="num">{show(metric.median)}</td>
      <td data-label="Cuarto alto" className="num">{show(metric.p75)}</td>
      <td data-label="Dónde quedas">
        {metric.median === null ? 'Aún no hay bastantes tiendas para comparar'
          : metric.quarter === null ? 'No hay datos suficientes de tu tienda'
            : QUARTERS[metric.quarter - 1]}
      </td>
    </tr>
  )
}
