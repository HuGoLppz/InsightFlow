/**
 * Cada cupón o promoción (D123): en cuántos pedidos se usó, cuánto se descontó y qué vendieron
 * esos pedidos enteros. Un pedido con dos cuenta en las dos: las filas no se suman, y se dice.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { Company, CurrencyPromotions } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import { currencySign, formatAmount, formatInteger } from '../../format'
import { options, t, tn } from '../../i18n'
import { Definitions } from '../geography/CountriesPage'
import type { Scope } from '../geography/usePlace'
import { MarginCells, MarginHeaders } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'

const SHOWN = 25

type PromotionOrder = 'name' | 'orders' | 'discounts' | 'price_discounts' | 'net_sales' | 'average' | 'margin'

const ORDERS = options<SortOption<PromotionOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas de sus pedidos', noun: 'ventas de sus pedidos', type: 'number' },
  { id: 'name', label: 'Promoción', noun: 'promoción', type: 'text' },
  { id: 'orders', label: 'Pedidos', noun: 'pedidos', type: 'number' },
  { id: 'discounts', label: 'Descontado aparte', noun: 'descontado aparte', type: 'number' },
  { id: 'price_discounts', label: 'Descuento en el precio', noun: 'descuento en el precio', type: 'number' },
  { id: 'average', label: 'Importe medio', noun: 'importe medio', type: 'number' },
], 'label', 'noun')

export function Promotions({ company, period, currency }: { company: Company, period: Scope, currency: string }) {
  const api = useApi()
  const promotions = useQuery({
    queryKey: ['promotions', company.id, period],
    queryFn: () => api.listPromotions(company.id, period),
    placeholderData: keepPreviousData,
  })
  const block = promotions.data?.by_currency.find((b) => b.currency === currency)
  return (
    <>
      <ErrorMessage error={promotions.error} />
      {promotions.isPending && <Loading shape="rows" text={t('Cargando promociones…')} />}
      {promotions.data && !block && <div className="notice">{t('Ninguna venta de este periodo lleva descuento ni promoción.')}</div>}
      {promotions.data && block && (
        <>
          <PromotionsTable block={block} busy={promotions.isFetching} />
          <Definitions definitions={promotions.data.definitions} />
        </>
      )}
    </>
  )
}

function PromotionsTable({ block, busy }: { block: CurrencyPromotions, busy: boolean }) {
  const { currency } = block
  const [shown, setShown] = useState(SHOWN)
  const priced = block.promotions.some((p) => p.price_discounts !== null)
  // Casi todos los programas descuentan en el precio o aparte: la columna que está a 0 sobra.
  const apart = !priced || block.promotions.some((p) => Number(p.discounts) !== 0)
  const withMargin = block.promotions.some((p) => p.margin)
  const sort = useSort<PromotionOrder>('orden_promociones', [
    ...ORDERS.filter(({ id }) => (priced || id !== 'price_discounts') && (apart || id !== 'discounts')), ...(withMargin ? [MARGIN_SORT] : [])], 'net_sales')
  const items = sortRows(block.promotions, sort, {
    name: (p) => p.name, orders: (p) => p.orders, discounts: (p) => p.discounts,
    price_discounts: (p) => p.price_discounts, net_sales: (p) => p.net_sales,
    average: (p) => p.average_order_value, margin: (p) => p.margin?.margin ?? null,
  })

  if (!block.promotions.some((p) => p.name !== null)) {
    return (
      <div className="notice">
        {t('Los descuentos de este periodo no dicen de qué cupón o promoción son. Si el archivo de origen lo tiene, indica su columna en el perfil al importar; para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
      </div>
    )
  }
  return (
    <>
      <p>
        {tn('{n} pedido llevó alguna promoción, con {net} de ventas netas.',
            '{n} pedidos llevaron alguna promoción, con {net} de ventas netas.',
            { n: block.promoted_orders, net: formatAmount(block.promoted_net_sales, currency) })}{' '}
        {t('Cada fila cuenta el pedido entero: uno con dos promociones está en las dos, así que las filas no se pueden sumar.')}
      </p>
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('promociones en {currency}', { currency })} />
        <table className="table table-records records-wide" aria-busy={busy}>
          <caption>{t('Promociones en {currency}, {order}', { currency, order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="name">{t('Promoción')}</SortHeader>
              <SortHeader sort={sort} id="orders" className="num">{t('Pedidos')}</SortHeader>
              {apart && <SortHeader sort={sort} id="discounts" className="num">{t('Descontado aparte')}</SortHeader>}
              {priced && <SortHeader sort={sort} id="price_discounts" className="num">{t('Descuento en el precio')}</SortHeader>}
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas de sus pedidos')}</SortHeader>
              <SortHeader sort={sort} id="average" className="num">{t('Importe medio')}</SortHeader>
              {withMargin && <MarginHeaders sort={sort} />}
            </tr>
          </thead>
          <tbody>
            {items.slice(0, shown).map((p) => (
              <tr key={p.key}>
                <td className="cell-title">{p.name ?? t('Sin motivo')}</td>
                <td className="num" data-label={t('Pedidos')}>{p.orders === null ? '—' : formatInteger(p.orders)}</td>
                {apart && <td className="num" data-label={t('Descontado aparte')}>{formatAmount(p.discounts)}</td>}
                {priced && (
                  <td className="num" data-label={t('Descuento en el precio')}>
                    {p.price_discounts === null ? '—' : formatAmount(p.price_discounts)}
                  </td>
                )}
                <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(p.net_sales)}</td>
                <td className="num" data-label={t('Importe medio')}>
                  {p.average_order_value === null ? '—' : formatAmount(p.average_order_value)}
                </td>
                {withMargin && <MarginCells margin={p.margin} currency={currency} />}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {items.length > shown && (
        <div>
          <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>
            {t('Ver más promociones')}
          </button>
        </div>
      )}
    </>
  )
}
