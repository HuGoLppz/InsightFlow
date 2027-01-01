/** Los bloques del informe de una moneda. Cada uno pide lo suyo; las cifras llegan de la API. */

import { useQuery } from '@tanstack/react-query'
import { Fragment, type ReactNode } from 'react'
import { useApi } from '../../api/context'
import type { Company, IndicatorSummary } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import {
  asSentence, formatAmount, formatCountry, formatDate, formatInteger, formatPercent, formatPercentChange, formatQuantity,
} from '../../format'
import { monthName } from '../targets/months'
import { EvolutionBars } from './EvolutionBars'
import { addMonths, monthDays } from './month'
import { options, t } from '../../i18n'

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

function Table({ caption, head, className = '', children }: {
  caption: string, head: string[], className?: string, children: ReactNode,
}) {
  return (
    <div className="table-wrap">
      <table className={`report-table ${className}`.trim()}>
        <caption className="visually-hidden">{caption}</caption>
        <thead>
          <tr>{head.map((name, i) => <th key={i} scope="col" className={i ? 'num' : undefined}>{name}</th>)}</tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}

const KINDS = options([
  { id: 'net_sales' as const, label: 'Ventas netas', money: true },
  { id: 'orders' as const, label: 'Pedidos', money: false },
  { id: 'units' as const, label: 'Unidades', money: false },
  { id: 'average_order_value' as const, label: 'Importe medio por pedido', money: true },
], 'label')

type FiguresProps = { month: string, currency: string, summary: IndicatorSummary, year?: IndicatorSummary }

/** Frente al mes anterior y, si lo hay, al mismo mes del año anterior, que va primero (D145). */
export function Figures({ month, currency, summary, year }: FiguresProps) {
  const current = summary.current.by_currency.find((c) => c.currency === currency)!
  const others = [
    ...(year ? [{ summary: year, name: monthName(monthDays(addMonths(month, -12)).from) }] : []),
    { summary, name: monthName(monthDays(addMonths(month, -1)).from) },
  ].map(({ summary: one, name }) => ({
    name,
    previous: one.previous?.by_currency.find((c) => c.currency === currency),
    changes: one.changes?.find((c) => c.currency === currency),
  }))

  function written(indicator: (typeof current)['net_sales'] | undefined, money: boolean) {
    if (!indicator?.available || indicator.value === null) return '—'
    return money ? formatAmount(String(indicator.value), currency) : formatQuantity(indicator.value)
  }

  return (
    <Block title={t('Cifras del mes')}>
      <Table caption={t('Cifras del mes en {currency}', { currency })} className="report-figures report-stack"
             head={[t('Indicador'), monthName(`${month}-01`), ...others.flatMap(({ name }) => [name, t('Variación')])]}>
        {KINDS.map(({ id, label, money }) => (
          <tr key={id}>
            <th scope="row">{label}</th>
            <td className="num" data-label={monthName(`${month}-01`)}><strong>{written(current[id], money)}</strong></td>
            {others.map(({ name, previous, changes }) => (
              <Fragment key={name}>
                <td className="num" data-label={name}>{written(previous?.[id], money)}</td>
                <td className="num" data-label={t('Variación')}>
                  {changes?.[id].available ? formatPercentChange(String(changes[id].value)) : '—'}
                </td>
              </Fragment>
            ))}
          </tr>
        ))}
      </Table>
      {summary.comparison_unavailable_reason && (
        <p className="report-note">{t('Sin comparación: {reason}.', { reason: summary.comparison_unavailable_reason })}</p>
      )}
      {KINDS.filter(({ id }) => !current[id].available).map(({ id, label }) => (
        <p key={id} className="report-note">{label}: {current[id].reason}.</p>
      ))}
    </Block>
  )
}

export function Evolution({ company, month, currency, first, last }: SectionProps & { first: string, last: string }) {
  const api = useApi()
  const start = monthDays(addMonths(month, -11)).from
  const period = { from: start > first ? start : first, to: monthDays(month).to }
  const evolution = useQuery({
    queryKey: ['evolution', company.id, period, 'month'],
    queryFn: () => api.getEvolution(company.id, period, 'month'),
  })
  // Un mes a medias no puede parecer una caída.
  const partial = (start: string) => start < first || monthDays(start.slice(0, 7)).to > last
  const points = evolution.data?.series.find((s) => s.currency === currency)?.points
  return (
    <Block title={t('Evolución mes a mes')} error={evolution.error}>
      {points && (
        <div className="report-columns">
          <EvolutionBars currency={currency} points={points} partial={partial} />
          <Table caption={t('Ventas netas por mes en {currency}', { currency })} head={[t('Mes'), t('Ventas netas')]}>
            {points.map((p) => (
              <tr key={p.period_start}>
                <th scope="row">{monthName(p.period_start)}{partial(p.period_start) && ` ${t('(incompleto)')}`}</th>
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
    <Block title={t('Mejores productos')} error={products.error}>
      {products.data && (products.data.items.length === 0
        ? <p className="report-note">{t('Las ventas del mes no dicen qué producto es.')}</p>
        : (
          <Table caption={t('Mejores productos en {currency}', { currency })}
                 head={[t('Producto'), t('Unidades'), t('Ventas netas')]}>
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
    <Block title={t('Países')} error={countries.error}>
      {rows && (
        <>
          <Table caption={t('Países en {currency}', { currency })} head={[t('País'), t('Peso'), t('Ventas netas')]}>
            {rows.slice(0, TOP).map((c) => (
              <tr key={c.key}>
                <th scope="row">{formatCountry(c)}</th>
                <td className="num">{c.share_pct === null ? '—' : formatPercent(c.share_pct)}</td>
                <td className="num">{formatAmount(c.net_sales, currency)}</td>
              </tr>
            ))}
          </Table>
          {rows.length > TOP && <p className="report-note">{t('Se enseñan los {top} primeros de {total}.', { top: TOP, total: rows.length })}</p>}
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
    <Block title={t('Clientes')} error={newReturning.error ?? segments.error}>
      {newReturning.data && !groups && <p className="report-note">{t('Las ventas del mes no identifican al cliente.')}</p>}
      {groups && (
        <>
          <Table caption={t('Clientes nuevos y recurrentes en {currency}', { currency })}
                 head={[t('Grupo'), t('Clientes'), t('Ventas netas'), t('Peso en ventas')]}>
            {([[t('Nuevos'), groups.new], [t('Recurrentes'), groups.returning]] as const).map(([name, group]) => (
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
              {t('Hay poca historia antes de este mes: algunos clientes nuevos pueden ser de antes.')}
            </p>
          )}
        </>
      )}
      {segments.data?.available && (
        <>
          <p className="report-note">
            {t('Grupos según las compras del {from} al {to}. Las cifras son las del cliente típico (mediana).',
               { from: formatDate(segmented.from), to: formatDate(segmented.to) })}
          </p>
          <Table caption={t('Grupos de clientes en {currency}', { currency })} className="report-stack"
                 head={[t('Grupo'), t('Clientes'), t('Peso en ventas'), t('Días sin comprar'), t('Pedidos'), t('Gasto')]}>
            {segments.data.groups.map((g) => (
              <tr key={g.number}>
                <th scope="row">{g.name}</th>
                <td className="num" data-label={t('Clientes')}>{formatInteger(g.customers)}</td>
                <td className="num" data-label={t('Peso en ventas')}>{formatPercent(g.net_sales_share)}</td>
                <td className="num" data-label={t('Días sin comprar')}>{formatQuantity(g.recency.median)}</td>
                <td className="num" data-label={t('Pedidos')}>{formatQuantity(g.frequency.median)}</td>
                <td className="num" data-label={t('Gasto')}>{formatAmount(g.monetary.median, currency)}</td>
              </tr>
            ))}
          </Table>
        </>
      )}
      {segments.data && !segments.data.available && segments.data.reason && (
        <p className="report-note">{t('Sin grupos: {reason}', { reason: asSentence(segments.data.reason) })}</p>
      )}
    </Block>
  )
}
