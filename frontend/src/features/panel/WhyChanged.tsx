/**
 * Por qué han cambiado las ventas (IMPROVEMENTS.md, mejora 44; D108): una frase en lenguaje
 * llano, el reparto entre pedidos e importe medio, y qué productos, categorías, tiendas y países
 * lo explican. Las cifras y el reparto llegan de la API; aquí solo se redactan.
 */

import type { CurrencyWhy, WhyBreakdown, WhyItem } from '../../api/types'
import { formatAmount, formatCountry, formatInteger } from '../../format'
import { perLanguage } from '../../i18n'
import './Panel.css'

const conjunction = perLanguage((which) => new Intl.ListFormat(which, { type: 'conjunction' }))

const isZero = (value: string) => /^-?0(\.0*)?$/.test(value)
const isDown = (value: string) => value.startsWith('-') && !isZero(value)
const unsigned = (value: string) => value.replace(/^-/, '')
const signed = (value: string, currency: string) =>
  `${isDown(value) || isZero(value) ? '' : '+'}${formatAmount(value, currency)}`

/** «Has vendido 1.200 € menos: 900 € porque hubo menos pedidos y …». */
function sentence(why: CurrencyWhy): string {
  const money = (value: string) => formatAmount(unsigned(value), why.currency)
  const headline = isZero(why.change) ? 'Has vendido lo mismo'
    : isDown(why.change) ? `Has vendido ${money(why.change)} menos` : `Has vendido ${money(why.change)} más`
  if (!why.split) return `${headline}.`
  const parts = [
    { value: why.split.orders,
      up: (x: string) => `${x} porque hubo más pedidos`,
      down: (x: string) => `${x} porque hubo menos pedidos` },
    { value: why.split.average_order,
      up: (x: string) => `${x} porque cada uno fue más grande`,
      down: (x: string) => `${x} porque cada uno fue más pequeño` },
    { value: why.split.outside_orders,
      up: (x: string) => `${x} porque hubo menos devoluciones y descuentos sueltos`,
      down: (x: string) => `${x} porque hubo más devoluciones y descuentos sueltos` },
  ].filter((part) => !isZero(part.value))
  if (parts.length === 0) return `${headline}.`
  // Si algún motivo va al revés que el total, cada importe dice si suma o resta.
  const mixed = isZero(why.change) || parts.some((part) => isDown(part.value) !== isDown(why.change))
  const amount = (value: string) =>
    !mixed ? money(value) : isDown(value) ? `${money(value)} menos` : `${money(value)} más`
  const reasons = parts.map((part) => (isDown(part.value) ? part.down : part.up)(amount(part.value)))
  return `${headline}: ${conjunction().format(reasons)}.`
}

export function WhyChangedCard({ why, definitions }: {
  why: CurrencyWhy, definitions: Record<string, string>,
}) {
  const { currency, current, previous, split } = why
  const id = `why-${currency}`
  const amount = (value: string | null) => (value === null ? '—' : formatAmount(value, currency))
  const count = (value: number | null) => (value === null ? '—' : formatInteger(value))
  const lists: { title: string, data: WhyBreakdown | null, name: (item: WhyItem) => string }[] = [
    { title: 'Productos', data: why.products, name: (item) => item.name ?? 'Sin producto' },
    { title: 'Categorías', data: why.categories, name: (item) => item.name ?? 'Sin categoría' },
    { title: 'Tiendas', data: why.stores, name: (item) => item.name ?? 'Sin tienda' },
    { title: 'Países', data: why.countries,
      name: (item) => formatCountry({ country_code: item.country_code, country_label: item.name }) },
  ]
  return (
    <section aria-labelledby={id} className="card stack-sm why">
      <h3 id={id}>Por qué han cambiado las ventas</h3>
      <p className="why-sentence">{sentence(why)}</p>
      {!split && why.split_reason && <div className="notice">{why.split_reason}</div>}
      {split && (
        <div className="table-wrap">
          <table className="table table-records records-narrow">
            <caption>Pedidos e importe medio en {currency}</caption>
            <thead>
              <tr>
                <th scope="col">Motivo</th>
                <th scope="col" className="num">Antes</th>
                <th scope="col" className="num">Ahora</th>
                <th scope="col" className="num">Efecto en las ventas</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row" className="cell-title">Número de pedidos</th>
                <td className="num" data-label="Antes:">{count(previous.orders)}</td>
                <td className="num" data-label="Ahora:">{count(current.orders)}</td>
                <td className="num cell-main" data-label="Efecto:">{signed(split.orders, currency)}</td>
              </tr>
              <tr>
                <th scope="row" className="cell-title">Importe medio por pedido</th>
                <td className="num" data-label="Antes:">{amount(previous.average_order)}</td>
                <td className="num" data-label="Ahora:">{amount(current.average_order)}</td>
                <td className="num cell-main" data-label="Efecto:">{signed(split.average_order, currency)}</td>
              </tr>
              {[previous, current].some((f) => f.outside_orders !== null && !isZero(f.outside_orders)) && (
                <tr>
                  <th scope="row" className="cell-title">Devoluciones y descuentos sueltos</th>
                  <td className="num" data-label="Antes:">{amount(previous.outside_orders)}</td>
                  <td className="num" data-label="Ahora:">{amount(current.outside_orders)}</td>
                  <td className="num cell-main" data-label="Efecto:">{signed(split.outside_orders, currency)}</td>
                </tr>
              )}
              <tr>
                <th scope="row" className="cell-title">Ventas netas</th>
                <td className="num" data-label="Antes:">{amount(previous.net_sales)}</td>
                <td className="num" data-label="Ahora:">{amount(current.net_sales)}</td>
                <td className="num cell-main" data-label="Cambio:">{signed(why.change, currency)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
      <div className="why-lists">
        {lists.map(({ title, data, name }) => data && (
          <div className="table-wrap" key={title}>
            <table className="table">
              <caption>{title} que más suman y restan</caption>
              <thead>
                <tr>
                  <th scope="col">{title}</th>
                  <th scope="col" className="num">Cambio</th>
                </tr>
              </thead>
              <tbody>
                {[...data.up, ...data.down].map((item) => (
                  <tr key={item.key}>
                    <th scope="row">{name(item)}</th>
                    <td className="num">{signed(item.change, currency)}</td>
                  </tr>
                ))}
                <tr className="why-rest">
                  <th scope="row">El resto</th>
                  <td className="num">{signed(data.rest, currency)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        ))}
      </div>
      <details className="kpi-definition">
        <summary>¿Cómo se calcula?</summary>
        {Object.values(definitions).map((text) => <p key={text}>{text}</p>)}
      </details>
    </section>
  )
}
