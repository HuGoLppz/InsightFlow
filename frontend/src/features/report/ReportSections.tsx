/** Los bloques del informe de una moneda. Cada uno pide lo suyo; las cifras llegan de la API. */

import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useApi } from '../../api/context'
import type { Company, IndicatorSummary } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import {
  asSentence, formatAmount, formatCountry, formatInteger, formatPercent, formatPercentChange, formatQuantity,
} from '../../format'
import { monthName } from '../targets/months'
import { EvolutionBars } from './EvolutionBars'
import { addMonths, monthDays } from './month'

const TOP = 8

type SectionProps = { company: Company, month: string, currency: string }

function Block({ title, error, children }: { title: string, error?: Error | null, children: ReactNode }) {
  return (
    <section className="report-block">
      <h3>{title}</h3>
      <ErrorMessage error={error ?? null} />
      {children}
    </section>
  )
}

function Table({ caption, head, children }: { caption: string, head: string[], children: ReactNode }) {
  return (
    <div className="table-wrap">
      <table className="report-table">
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>{head.map((name, i) => <th key={name} scope="col" className={i ? 'num' : undefined}>{name}</th>)}</tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}

const KINDS = [
  { id: 'net_sales', label: 'Ventas netas', money: true },
  { id: 'orders', label: 'Pedidos', money: false },
  { id: 'units', label: 'Unidades', money: false },
  { id: 'average_order_value', label: 'Importe medio por pedido', money: true },
] as const

export function Figures({ month, currency, summary }: { month: string, currency: string, summary: IndicatorSummary }) {
  const current = summary.current.by_currency.find((c) => c.currency === currency)!
  const previous = summary.previous?.by_currency.find((c) => c.currency === currency)
  const changes = summary.changes?.find((c) => c.currency === currency)
  const before = monthName(monthDays(addMonths(month, -1)).from)

  function written(indicator: (typeof current)['net_sales'] | undefined, money: boolean) {
    if (!indicator?.available || indicator.value === null) return '—'
    return money ? formatAmount(String(indicator.value), currency) : formatQuantity(indicator.value)
  }

  return (
    <Block title="Cifras del mes">
      <Table caption={`Cifras del mes en ${currency}`} head={['Indicador', monthName(`${month}-01`), before, 'Variación']}>
        {KINDS.map(({ id, label, money }) => (
          <tr key={id}>
            <th scope="row">{label}</th>
            <td className="num"><strong>{written(current[id], money)}</strong></td>
            <td className="num">{written(previous?.[id], money)}</td>
            <td className="num">
              {changes?.[id].available ? formatPercentChange(String(changes[id].value)) : '—'}
            </td>
          </tr>
        ))}
      </Table>
      {summary.comparison_unavailable_reason && (
        <p className="report-note">Sin comparación: {summary.comparison_unavailable_reason}.</p>
      )}
      {KINDS.filter(({ id }) => !current[id].available).map(({ id, label }) => (
        <p key={id} className="report-note">{label}: {current[id].reason}.</p>
      ))}
    </Block>
  )
}

export function Evolution({ company, month, currency, first }: SectionProps & { first: string }) {
  const api = useApi()
  const start = monthDays(addMonths(month, -11)).from
  const period = { from: start > first ? start : first, to: monthDays(month).to }
  const evolution = useQuery({
    queryKey: ['evolution', company.id, period, 'month'],
    queryFn: () => api.getEvolution(company.id, period, 'month'),
  })
  const points = evolution.data?.series.find((s) => s.currency === currency)?.points
  return (
    <Block title="Evolución mes a mes" error={evolution.error}>
      {points && (
        <div className="report-columns">
          <EvolutionBars currency={currency} points={points} />
          <Table caption={`Ventas netas por mes en ${currency}`} head={['Mes', 'Ventas netas']}>
            {points.map((p) => (
              <tr key={p.period_start}>
                <th scope="row">{monthName(p.period_start)}</th>
                <td className="num">{formatAmount(p.net_sales, currency)}</td>
              </tr>
            ))}
          </Table>
        </div>
      )}
    </Block>
  )
}

export function Products({ company, month, currency }: SectionProps) {
  const api = useApi()
  const period = monthDays(month)
  const products = useQuery({
    queryKey: ['report-products', company.id, period, currency],
    queryFn: () => api.listProducts(company.id, period, currency, { limit: TOP }),
  })
  return (
    <Block title="Mejores productos" error={products.error}>
      {products.data && (products.data.items.length === 0
        ? <p className="report-note">Las ventas del mes no dicen qué producto es.</p>
        : (
          <Table caption={`Mejores productos en ${currency}`} head={['Producto', 'Unidades', 'Ventas netas']}>
            {products.data.items.map((p) => (
              <tr key={p.product_ref}>
                <th scope="row">{p.product_name ?? p.product_ref}</th>
                <td className="num">{p.units === null ? '—' : formatQuantity(p.units)}</td>
                <td className="num">{formatAmount(p.net_sales, currency)}</td>
              </tr>
            ))}
          </Table>
        ))}
    </Block>
  )
}

export function Countries({ company, month, currency }: SectionProps) {
  const api = useApi()
  const period = monthDays(month)
  const countries = useQuery({
    queryKey: ['report-countries', company.id, period],
    queryFn: () => api.listCountries(company.id, period),
  })
  const rows = countries.data?.by_currency.find((c) => c.currency === currency)?.countries
  return (
    <Block title="Países" error={countries.error}>
      {rows && (
        <>
          <Table caption={`Países en ${currency}`} head={['País', 'Peso', 'Ventas netas']}>
            {rows.slice(0, TOP).map((c) => (
              <tr key={c.key}>
                <th scope="row">{formatCountry(c)}</th>
                <td className="num">{c.share_pct === null ? '—' : formatPercent(c.share_pct)}</td>
                <td className="num">{formatAmount(c.net_sales, currency)}</td>
              </tr>
            ))}
          </Table>
          {rows.length > TOP && <p className="report-note">Se enseñan los {TOP} primeros de {rows.length}.</p>}
        </>
      )}
    </Block>
  )
}

export function Customers({ company, month, currency, first }: SectionProps & { first: string }) {
  const api = useApi()
  const period = monthDays(month)
  const year = monthDays(addMonths(month, -11)).from
  const segmented = { from: year > first ? year : first, to: period.to }
  const newReturning = useQuery({
    queryKey: ['report-new-returning', company.id, period],
    queryFn: () => api.getNewReturning(company.id, period),
  })
  const segments = useQuery({
    queryKey: ['report-segments', company.id, segmented, currency],
    queryFn: () => api.getSegments(company.id, segmented, currency),
  })
  const groups = newReturning.data?.by_currency.find((c) => c.currency === currency)

  return (
    <Block title="Clientes" error={newReturning.error ?? segments.error}>
      {newReturning.data && !groups && <p className="report-note">Las ventas del mes no identifican al cliente.</p>}
      {groups && (
        <>
          <Table caption={`Clientes nuevos y recurrentes en ${currency}`}
                 head={['Grupo', 'Clientes', 'Ventas netas', 'Peso en ventas']}>
            {([['Nuevos', groups.new], ['Recurrentes', groups.returning]] as const).map(([name, group]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td className="num">{formatInteger(group.customers)}</td>
                <td className="num">{formatAmount(group.net_sales, currency)}</td>
                <td className="num">
                  {group.net_sales_share_pct === null ? '—' : formatPercent(group.net_sales_share_pct)}
                </td>
              </tr>
            ))}
          </Table>
          {groups.short_history && (
            <p className="report-note">
              Hay poca historia antes de este mes: algunos clientes nuevos pueden ser de antes.
            </p>
          )}
        </>
      )}
      {segments.data?.available && (
        <>
          <p className="report-note">
            Segmentos según las compras del {segmented.from.split('-').reverse().join('/')} al{' '}
            {segmented.to.split('-').reverse().join('/')}. Las cifras son las del cliente típico (mediana).
          </p>
          <Table caption={`Segmentos de clientes en ${currency}`}
                 head={['Segmento', 'Clientes', 'Peso en ventas', 'Días sin comprar', 'Pedidos', 'Gasto']}>
            {segments.data.groups.map((g) => (
              <tr key={g.number}>
                <th scope="row">Segmento {g.number}</th>
                <td className="num">{formatInteger(g.customers)}</td>
                <td className="num">{formatPercent(g.net_sales_share)}</td>
                <td className="num">{formatQuantity(g.recency.median)}</td>
                <td className="num">{formatQuantity(g.frequency.median)}</td>
                <td className="num">{formatAmount(g.monetary.median, currency)}</td>
              </tr>
            ))}
          </Table>
        </>
      )}
      {segments.data && !segments.data.available && segments.data.reason && (
        <p className="report-note">Sin segmentos: {asSentence(segments.data.reason)}</p>
      )}
    </Block>
  )
}
