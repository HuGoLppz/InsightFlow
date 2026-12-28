/**
 * Cómo se reparten los clientes del RFM (InsightFlow.md §7.4): su valor, en 10 grupos
 * iguales (D50), y su actividad, por pedidos y por días desde la última compra (D51).
 * Tablas con una barra en cada porcentaje; todas las cifras llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, CustomerDistribution, DistributionBand } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatInteger, formatPercent } from '../../format'
import type { Scope } from '../geography/usePlace'
import '../geography/Analysis.css'
import { t, tn, tx } from '../../i18n'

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
        <h3 id={id}>{t('Distribución de valor y actividad')}</h3>
        <p className="muted small">
          {t('Los porcentajes son sobre los clientes que entran en el RFM y sus ventas netas.')}
        </p>
      </div>
      <ErrorMessage error={distribution.error} />
      {distribution.isPending && <Loading shape="chart" text={t('Calculando la distribución…')} />}
      {data && !data.available && <div className="notice">{t('No hay distribución: {reason}.', { reason: data.reason ?? '' })}</div>}
      {data?.available && (
        <>
          {data.value_reason
            ? <div className="notice">{t('No hay reparto por valor: {reason}.', { reason: data.value_reason })}</div>
            : <ValueTable data={data} />}
          <div className="activity-grid">
            <BandTable caption={t('Actividad: pedidos en el periodo')} header={t('Pedidos')} bands={data.orders}
                       unit="orders" />
            <BandTable caption={t('Actividad: días desde la última compra')} header={t('Última compra')}
                       bands={data.recency} unit="days" />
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
        {tx('Los <b>{customers}</b> clientes con más ventas netas reúnen el <b>{percent}</b> del total.',
            { customers: formatInteger(top.customers), percent: formatPercent(top.net_sales_share_pct),
              b: (text) => <strong>{text}</strong> })}
      </p>
      <div className="table-wrap">
        <table className="table table-records records-wide">
          <caption>{t('Valor: clientes en 10 grupos iguales, de más a menos ventas netas')}</caption>
          <thead>
            <tr>
              <th scope="col">{t('Grupo')}</th>
              <th scope="col" className="num">{t('Clientes')}</th>
              <th scope="col" className="num">{t('Ventas netas por cliente ({currency})', { currency: data.currency })}</th>
              <th scope="col" className="num">{t('Ventas netas ({currency})', { currency: data.currency })}</th>
              <th scope="col">{t('% de las ventas')}</th>
              <th scope="col" className="num">{t('% acumulado')}</th>
            </tr>
          </thead>
          <tbody>
            {data.value.map((tenth) => (
              <tr key={tenth.number}>
                <th scope="row" className="cell-title" data-label={t('Grupo')}>{tenth.number}</th>
                <td className="num" data-label={t('Clientes')}>{formatInteger(tenth.customers)}</td>
                <td className="num nowrap" data-label={t('Por cliente')}>{formatAmount(tenth.min)} – {formatAmount(tenth.max)}</td>
                <td className="num cell-main" data-unit={data.currency}>{formatAmount(tenth.net_sales)}</td>
                <td data-label={t('De las ventas')}><Share value={tenth.net_sales_share_pct} /></td>
                <td className="num" data-label={t('Acumulado')}>{formatPercent(tenth.cumulative_share_pct)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

function BandTable({ caption, header, bands, unit }: {
  caption: string, header: string, bands: DistributionBand[], unit: 'orders' | 'days',
}) {
  return (
    <div className="table-wrap">
      <table className="table table-records records-narrow">
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">{header}</th>
            <th scope="col" className="num">{t('Clientes')}</th>
            <th scope="col">{t('% de los clientes')}</th>
            <th scope="col" className="num">{t('% de las ventas')}</th>
          </tr>
        </thead>
        <tbody>
          {bands.map((band) => (
            <tr key={band.min}>
              <th scope="row" className="nowrap cell-title">{bandLabel(band, unit)}</th>
              <td className="num cell-main" data-unit={t('clientes')}>{formatInteger(band.customers)}</td>
              <td data-label={t('De los clientes')}><Share value={band.share_pct} /></td>
              <td className="num" data-label={t('De las ventas')}>{formatPercent(band.net_sales_share_pct)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** «1 pedido», «4 – 5 pedidos» o «Más de 20 pedidos». */
function bandLabel({ min, max }: DistributionBand, unit: 'orders' | 'days'): string {
  const orders = unit === 'orders'
  if (max === null) {
    const vars = { n: formatInteger(min - 1) }
    return orders ? t('Más de {n} pedidos', vars) : t('Más de {n} días', vars)
  }
  if (min === max) {
    return orders ? tn('{n} pedido', '{n} pedidos', { n: min }) : tn('{n} día', '{n} días', { n: min })
  }
  const vars = { min: formatInteger(min), max: formatInteger(max) }
  return orders ? t('{min} – {max} pedidos', vars) : t('{min} – {max} días', vars)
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
