/**
 * Cómo se reparten los clientes del RFM (InsightFlow.md §7.4): su valor, en 10 grupos
 * iguales (D50), y su actividad, por pedidos y por días desde la última compra (D51).
 * Tablas con una barra en cada porcentaje; todas las cifras llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, CustomerDistribution, DistributionBand } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatInteger, formatPercent } from '../../format'
import type { Scope } from '../geography/usePlace'
import '../geography/Analysis.css'

export function DistributionSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `distribution-${currency}`
  const distribution = useQuery({
    queryKey: ['customer-distribution', company.id, currency, period],
    queryFn: () => api.getCustomerDistribution(company.id, period, currency),
    placeholderData: keepPreviousData,
  })
  const data = distribution.data

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={distribution.isFetching}>
      <div className="section-head">
        <h3 id={id}>Distribución de valor y actividad</h3>
        <p className="muted small">
          Los porcentajes son sobre los clientes que entran en el RFM y sus ventas netas.
        </p>
      </div>
      <ErrorMessage error={distribution.error} />
      {distribution.isPending && <p className="muted">Calculando la distribución…</p>}
      {data && !data.available && <div className="notice">No hay distribución: {data.reason}.</div>}
      {data?.available && (
        <>
          {data.value_reason
            ? <div className="notice">No hay reparto por valor: {data.value_reason}.</div>
            : <ValueTable data={data} />}
          <div className="activity-grid">
            <BandTable caption="Actividad: pedidos en el periodo" header="Pedidos" bands={data.orders}
                       one="pedido" many="pedidos" />
            <BandTable caption="Actividad: días desde la última compra" header="Última compra"
                       bands={data.recency} one="día" many="días" />
          </div>
        </>
      )}
    </section>
  )
}

function ValueTable({ data }: { data: CustomerDistribution }) {
  const [top] = data.value
  return (
    <>
      <p className="distribution-headline">
        Los <strong>{formatInteger(top.customers)}</strong> clientes con más ventas netas reúnen
        el <strong>{formatPercent(top.net_sales_share_pct)}</strong> del total.
      </p>
      <div className="table-wrap">
        <table className="table table-records records-wide">
          <caption>Valor: clientes en 10 grupos iguales, de más a menos ventas netas</caption>
          <thead>
            <tr>
              <th scope="col">Grupo</th>
              <th scope="col" className="num">Clientes</th>
              <th scope="col" className="num">Ventas netas por cliente ({data.currency})</th>
              <th scope="col" className="num">Ventas netas ({data.currency})</th>
              <th scope="col">% de las ventas</th>
              <th scope="col" className="num">% acumulado</th>
            </tr>
          </thead>
          <tbody>
            {data.value.map((tenth) => (
              <tr key={tenth.number}>
                <th scope="row" className="cell-title" data-label="Grupo">{tenth.number}</th>
                <td className="num" data-label="Clientes">{formatInteger(tenth.customers)}</td>
                <td className="num nowrap" data-label="Por cliente">{formatAmount(tenth.min)} – {formatAmount(tenth.max)}</td>
                <td className="num cell-main" data-unit={data.currency}>{formatAmount(tenth.net_sales)}</td>
                <td data-label="De las ventas"><Share value={tenth.net_sales_share_pct} /></td>
                <td className="num" data-label="Acumulado">{formatPercent(tenth.cumulative_share_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function BandTable({ caption, header, bands, one, many }: {
  caption: string, header: string, bands: DistributionBand[], one: string, many: string,
}) {
  return (
    <div className="table-wrap">
      <table className="table table-records records-narrow">
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">{header}</th>
            <th scope="col" className="num">Clientes</th>
            <th scope="col">% de los clientes</th>
            <th scope="col" className="num">% de las ventas</th>
          </tr>
        </thead>
        <tbody>
          {bands.map((band) => (
            <tr key={band.min}>
              <th scope="row" className="nowrap cell-title">{bandLabel(band, one, many)}</th>
              <td className="num cell-main" data-unit="clientes">{formatInteger(band.customers)}</td>
              <td data-label="De los clientes"><Share value={band.share_pct} /></td>
              <td className="num" data-label="De las ventas">{formatPercent(band.net_sales_share_pct)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** «1 pedido», «4 – 5 pedidos» o «Más de 20 pedidos». */
function bandLabel({ min, max }: DistributionBand, one: string, many: string): string {
  if (max === null) return `Más de ${formatInteger(min - 1)} ${many}`
  if (min === max) return `${formatInteger(min)} ${min === 1 ? one : many}`
  return `${formatInteger(min)} – ${formatInteger(max)} ${many}`
}

function Share({ value }: { value: string }) {
  return (
    <span className="share-cell">
      <span className="share-track" aria-hidden="true">
        {/* A 0, sin barra: .share-fill tiene un ancho mínimo. */}
        {Number(value) > 0 && <span className="share-fill" style={{ width: `${Math.min(100, Number(value))}%` }} />}
      </span>
      <span className="num">{formatPercent(value)}</span>
    </span>
  )
}
