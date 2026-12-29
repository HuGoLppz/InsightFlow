/**
 * Por qué han cambiado las ventas (IMPROVEMENTS.md, mejora 44; D108): una frase en lenguaje
 * llano, cuánto suma o resta cada motivo y, al abrirlo, qué productos, categorías, tiendas y países
 * lo explican. Las cifras y el reparto llegan de la API; aquí solo se redactan.
 */

import type { CurrencyWhy, WhyBreakdown, WhyItem } from '../../api/types'
import { formatAmount, formatCountry, formatInteger, formatMoney, formatPrice } from '../../format'
import { perLanguage, t } from '../../i18n'
import './Panel.css'

const conjunction = perLanguage((which) => new Intl.ListFormat(which, { type: 'conjunction' }))

const isZero = (value: string) => /^-?0(\.0*)?$/.test(value)
const isDown = (value: string) => value.startsWith('-') && !isZero(value)
const unsigned = (value: string) => value.replace(/^-/, '')
const signed = (value: string, currency?: string) =>
  `${isDown(value) || isZero(value) ? '' : '+'}${formatAmount(value, currency)}`

type Reason = { value: string, up: string, down: string, same: string, detail: string }

/** «Has vendido 1.200 € menos: hubo menos pedidos y cada uno fue más pequeño». Cuánto es cada motivo, en las barras. */
function sentence(why: CurrencyWhy): string {
  const amount = formatMoney(unsigned(why.change), why.currency)
  const headline = isZero(why.change) ? t('Has vendido lo mismo')
    : isDown(why.change) ? t('Has vendido {amount} menos', { amount }) : t('Has vendido {amount} más', { amount })
  if (!why.split) return `${headline}.`
  const { orders, average_order: average, outside_orders: outside } = why.split
  const reasons = [
    ...(isZero(orders) ? [] : [isDown(orders) ? t('hubo menos pedidos') : t('hubo más pedidos')]),
    ...(isZero(average) ? [] : [isDown(average) ? t('cada uno fue más pequeño') : t('cada uno fue más grande')]),
    ...(isZero(outside) ? [] : [isDown(outside) ? t('hubo más devoluciones y descuentos sueltos') : t('hubo menos devoluciones y descuentos sueltos')]),
  ]
  return reasons.length === 0 ? `${headline}.` : `${headline}: ${conjunction().format(reasons)}.`
}

/** Cuánto suma o resta cada motivo, desde una misma línea de cero. */
function ReasonBars({ why }: { why: CurrencyWhy }) {
  const { currency, current, previous, split } = why
  if (!split) return null
  const both = (now: string | null, before: string | null) => t('{now} frente a {before}', {
    now: now === null ? '—' : formatPrice(now, currency), before: before === null ? '—' : formatPrice(before, currency) })
  const reasons: Reason[] = [
    { value: split.orders, up: t('Más pedidos'), down: t('Menos pedidos'), same: t('Los mismos pedidos'),
      detail: t('{now} frente a {before}', { now: count(current.orders), before: count(previous.orders) }) },
    { value: split.average_order, up: t('Cada pedido, más grande'), down: t('Cada pedido, más pequeño'), same: t('Cada pedido, igual'),
      detail: t('{amounts}, antes de devoluciones', { amounts: both(current.average_order, previous.average_order) }) },
    ...(hasOutside(why) ? [{
      value: split.outside_orders, up: t('Menos devoluciones y descuentos sueltos'), down: t('Más devoluciones y descuentos sueltos'),
      same: t('Las mismas devoluciones y descuentos sueltos'), detail: both(current.outside_orders, previous.outside_orders) }] : []),
  ]
  // Solo dibuja: todas las barras comparten escala, con sitio a cada lado de cero para la más larga.
  const drawn = reasons.map(({ value }) => Number(value))
  const low = Math.min(0, ...drawn), high = Math.max(0, ...drawn)
  const share = (value: number) => `${(high === low ? 0 : (value / (high - low)) * 100).toFixed(2)}%`
  return (
    <ul className="why-bars">
      {reasons.map(({ value, up, down, same, detail }, index) => (
        <li key={index}>
          <p className="why-reason">
            <span>{isZero(value) ? same : isDown(value) ? down : up}</span>
            <span className="num">{formatMoney(value, currency, true)}</span>
          </p>
          <div className="why-track" aria-hidden="true">
            <i className="why-zero" style={{ left: share(-low) }} />
            <i className={isDown(value) ? 'why-less' : 'why-more'}
               style={{ left: share(Math.min(drawn[index], 0) - low), width: share(Math.abs(drawn[index])) }} />
          </div>
          <p className="today-sub">{detail}</p>
        </li>
      ))}
    </ul>
  )
}

const count = (value: number | null) => (value === null ? '—' : formatInteger(value))
const hasOutside = ({ previous, current }: CurrencyWhy) =>
  [previous, current].some((f) => f.outside_orders !== null && !isZero(f.outside_orders))

export function WhyChangedCard({ why, definitions }: {
  why: CurrencyWhy, definitions: Record<string, string>,
}) {
  const { currency, current, previous, split } = why
  const id = `why-${currency}`
  // La moneda va en el título de la tabla: así caben sus cuatro columnas.
  const amount = (value: string | null) => (value === null ? '—' : formatAmount(value))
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
    <section aria-labelledby={id} className="today-part why">
      <h3 id={id}>{t('Por qué han cambiado las ventas')}</h3>
      <p className="why-sentence">{sentence(why)}</p>
      {!split && why.split_reason && <div className="notice">{why.split_reason}</div>}
      <ReasonBars why={why} />
      <details className="why-more-detail">
        <summary>{t('Ver el detalle')}</summary>
        {split && (
          <div className="table-wrap">
            <table className="table table-records records-narrow">
              <caption>{t('Pedidos e importe medio en {currency}', { currency })}</caption>
              <thead>
                <tr>
                  <th scope="col">{t('Motivo')}</th>
                  <th scope="col" className="num">{t('Antes')}</th>
                  <th scope="col" className="num">{t('Ahora')}</th>
                  <th scope="col" className="num">{t('Cambio')}</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row" className="cell-title">{t('Número de pedidos')}</th>
                  <td className="num" data-label={t('Antes:')}>{count(previous.orders)}</td>
                  <td className="num" data-label={t('Ahora:')}>{count(current.orders)}</td>
                  <td className="num cell-main" data-label={t('Efecto:')}>{signed(split.orders)}</td>
                </tr>
                <tr>
                  <th scope="row" className="cell-title">{t('Importe medio antes de devoluciones')}</th>
                  <td className="num" data-label={t('Antes:')}>{amount(previous.average_order)}</td>
                  <td className="num" data-label={t('Ahora:')}>{amount(current.average_order)}</td>
                  <td className="num cell-main" data-label={t('Efecto:')}>{signed(split.average_order)}</td>
                </tr>
                {hasOutside(why) && (
                  <tr>
                    <th scope="row" className="cell-title">{t('Devoluciones y descuentos sueltos')}</th>
                    <td className="num" data-label={t('Antes:')}>{amount(previous.outside_orders)}</td>
                    <td className="num" data-label={t('Ahora:')}>{amount(current.outside_orders)}</td>
                    <td className="num cell-main" data-label={t('Efecto:')}>{signed(split.outside_orders)}</td>
                  </tr>
                )}
                <tr>
                  <th scope="row" className="cell-title">{t('Ventas netas')}</th>
                  <td className="num" data-label={t('Antes:')}>{amount(previous.net_sales)}</td>
                  <td className="num" data-label={t('Ahora:')}>{amount(current.net_sales)}</td>
                  <td className="num cell-main" data-label={t('Cambio:')}>{signed(why.change)}</td>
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
      </details>
      <details className="kpi-definition">
        <summary>{t('¿Cómo se calcula?')}</summary>
        {Object.values(definitions).map((text) => <p key={text}>{text}</p>)}
      </details>
    </section>
  )
}
