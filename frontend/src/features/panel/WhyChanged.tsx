/**
 * Por qué han cambiado las ventas (IMPROVEMENTS.md, mejora 44; D108): una frase en lenguaje
 * llano, el reparto entre pedidos e importe medio, y qué productos, categorías, tiendas y países
 * lo explican. Las cifras y el reparto llegan de la API; aquí solo se redactan.
 */

import type { CurrencyWhy, WhyBreakdown, WhyItem } from '../../api/types'
import { formatAmount, formatCountry, formatInteger } from '../../format'
import { perLanguage, t } from '../../i18n'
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
  const headline = isZero(why.change) ? t('Has vendido lo mismo')
    : isDown(why.change) ? t('Has vendido {amount} menos', { amount: money(why.change) })
      : t('Has vendido {amount} más', { amount: money(why.change) })
  if (!why.split) return `${headline}.`
  const parts = [
    { value: why.split.orders,
      up: (x: string) => t('{amount} porque hubo más pedidos', { amount: x }),
      down: (x: string) => t('{amount} porque hubo menos pedidos', { amount: x }) },
    { value: why.split.average_order,
      up: (x: string) => t('{amount} porque cada uno fue más grande', { amount: x }),
      down: (x: string) => t('{amount} porque cada uno fue más pequeño', { amount: x }) },
    { value: why.split.outside_orders,
      up: (x: string) => t('{amount} porque hubo menos devoluciones y descuentos sueltos', { amount: x }),
      down: (x: string) => t('{amount} porque hubo más devoluciones y descuentos sueltos', { amount: x }) },
  ].filter((part) => !isZero(part.value))
  if (parts.length === 0) return `${headline}.`
  // Si algún motivo va al revés que el total, cada importe dice si suma o resta.
  const mixed = isZero(why.change) || parts.some((part) => isDown(part.value) !== isDown(why.change))
  const amount = (value: string) =>
    !mixed ? money(value) : isDown(value) ? t('{amount} menos', { amount: money(value) })
      : t('{amount} más', { amount: money(value) })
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
  const lists: { title: string, caption: string, data: WhyBreakdown | null, name: (item: WhyItem) => string }[] = [
    { title: t('Productos'), caption: t('Productos que más suman y restan'), data: why.products,
      name: (item) => item.name ?? t('Sin producto') },
    { title: t('Categorías'), caption: t('Categorías que más suman y restan'), data: why.categories,
      name: (item) => item.name ?? t('Sin categoría') },
    { title: t('Tiendas'), caption: t('Tiendas que más suman y restan'), data: why.stores,
      name: (item) => item.name ?? t('Sin tienda') },
    { title: t('Países'), caption: t('Países que más suman y restan'), data: why.countries,
      name: (item) => formatCountry({ country_code: item.country_code, country_label: item.name }) },
  ]
  return (
    <section aria-labelledby={id} className="card stack-sm why">
      <h3 id={id}>{t('Por qué han cambiado las ventas')}</h3>
      <p className="why-sentence">{sentence(why)}</p>
      {!split && why.split_reason && <div className="notice">{why.split_reason}</div>}
      {split && (
        <div className="table-wrap">
          <table className="table table-records records-narrow">
            <caption>{t('Pedidos e importe medio en {currency}', { currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Motivo')}</th>
                <th scope="col" className="num">{t('Antes')}</th>
                <th scope="col" className="num">{t('Ahora')}</th>
                <th scope="col" className="num">{t('Efecto en las ventas')}</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row" className="cell-title">{t('Número de pedidos')}</th>
                <td className="num" data-label={t('Antes:')}>{count(previous.orders)}</td>
                <td className="num" data-label={t('Ahora:')}>{count(current.orders)}</td>
                <td className="num cell-main" data-label={t('Efecto:')}>{signed(split.orders, currency)}</td>
              </tr>
              <tr>
                <th scope="row" className="cell-title">{t('Importe medio por pedido')}</th>
                <td className="num" data-label={t('Antes:')}>{amount(previous.average_order)}</td>
                <td className="num" data-label={t('Ahora:')}>{amount(current.average_order)}</td>
                <td className="num cell-main" data-label={t('Efecto:')}>{signed(split.average_order, currency)}</td>
              </tr>
              {[previous, current].some((f) => f.outside_orders !== null && !isZero(f.outside_orders)) && (
                <tr>
                  <th scope="row" className="cell-title">{t('Devoluciones y descuentos sueltos')}</th>
                  <td className="num" data-label={t('Antes:')}>{amount(previous.outside_orders)}</td>
                  <td className="num" data-label={t('Ahora:')}>{amount(current.outside_orders)}</td>
                  <td className="num cell-main" data-label={t('Efecto:')}>{signed(split.outside_orders, currency)}</td>
                </tr>
              )}
              <tr>
                <th scope="row" className="cell-title">{t('Ventas netas')}</th>
                <td className="num" data-label={t('Antes:')}>{amount(previous.net_sales)}</td>
                <td className="num" data-label={t('Ahora:')}>{amount(current.net_sales)}</td>
                <td className="num cell-main" data-label={t('Cambio:')}>{signed(why.change, currency)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
      <div className="why-lists">
        {lists.map(({ title, caption, data, name }) => data && (
          <div className="table-wrap" key={title}>
            <table className="table">
              <caption>{caption}</caption>
              <thead>
                <tr>
                  <th scope="col">{title}</th>
                  <th scope="col" className="num">{t('Cambio')}</th>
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
                  <th scope="row">{t('El resto')}</th>
                  <td className="num">{signed(data.rest, currency)}</td>
                </tr>
              </tbody>
            </table>
          </div>
        ))}
      </div>
      <details className="kpi-definition">
        <summary>{t('¿Cómo se calcula?')}</summary>
        {Object.values(definitions).map((text) => <p key={text}>{text}</p>)}
      </details>
    </section>
  )
}
