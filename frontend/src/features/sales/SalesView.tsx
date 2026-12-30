/**
 * Las ventas repartidas por tienda, país, región…: cuánto suman, la lista y, de lo elegido, sus
 * cifras y su evolución (D134). Cada moneda en su bloque (D24); todas las cifras son de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import type { CompareQuery } from '../../api/client'
import type { ComparedFigures, Company, EvolutionSeries, MarginFigures, OtherPeriod } from '../../api/types'
import { Loading } from '../../components/Loading'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useScreen } from '../../components/useScreen'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import { currencySign, formatAmount, formatInteger, formatPercent, formatQuantity } from '../../format'
import { options, t } from '../../i18n'
import { ComparedCells, ComparedHeaders } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { useScreenLink } from '../filters/kept'
import { ShareCell } from '../geography/ShareCell'
import { largest } from '../geography/shares'
import { MarginCells, MarginHeaders } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'
import type { Granularity, Period } from '../panel/period'
import { salesFigure, type Figure } from '../products/figures'
import { Figures, ListAndDetail, PickedPanel, PickLink } from '../products/PickedLayout'
import { ListTotal, ViewBody } from '../products/ViewBody'
import { useChosen } from './chosen'
import './Sales.css'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

const SHOWN = 25

export type SalesRow = {
  key: string
  name: string
  /** El nombre fuera de la lista, si ahí no basta: «Córdoba (España)». */
  fullName?: string
  /** Debajo del nombre: el país de una región. */
  under?: ReactNode
  /** El país de una región: también se puede ordenar por él. */
  group?: string
  net_sales: string
  share_pct: string | null
  orders: number | null
  customers: number
  units?: string | null
  average?: string | null
  margin?: MarginFigures | null
  compared?: ComparedFigures | null
}

export type SalesBlock = {
  currency: string, net_sales: string, rows: SalesRow[]
  compared?: ComparedFigures | null, margin?: MarginFigures | null
}

type Points = { key: string, granularity: string, points: EvolutionSeries['points'] | undefined }

/** Lo que cambia entre tiendas, países y regiones. */
export type SalesKind = {
  id: string
  title: (currency: string) => string
  caption: (currency: string, order: string) => string
  /** «países en EUR»: para el selector de orden y la descarga. */
  what: (currency: string) => string
  /** «de ventas netas en 5 países.» */
  total: (rows: SalesRow[]) => string
  /** La columna del nombre, y cómo se dice en «por …». */
  column: { label: string, noun: string }
  group?: { label: string, noun: string }
  more: string
  /** Los filtros de otras pantallas que limitan a este. */
  filter: (key: string) => Record<string, string>
  /** Las pantallas que admiten ese filtro. */
  links: { label: string, path: string, of: (name: string) => string }[]
  evolution: (key: string, currency: string, granularity: Granularity) => Promise<Points>
  exports: (currency: string) => ReactNode
}

type Props = {
  company: Company, period: Period, compare: CompareQuery, kind: SalesKind
  granularity: Granularity, onGranularity: (g: Granularity) => void
}

export function SalesView({ data, blocks, busy, missing, ...props }: Props & {
  data: { date_from: string, date_to: string, definitions: Record<string, string>, comparison?: OtherPeriod | null }
  blocks: SalesBlock[], busy: boolean, missing?: ReactNode,
}) {
  const { alone } = useChosen()
  if (alone) {
    const row = blocks.find((block) => block.currency === alone.currency)?.rows.find(({ key }) => key === alone.key)
    return <ChosenPanel {...props} alone currency={alone.currency} id={alone.key} name={alone.name} row={row} />
  }
  return (
    <ViewBody company={props.company} period={props.period} data={{ ...data, by_currency: blocks }} busy={busy} missing={missing}>
      {(block, single) => <CurrencyBlock key={block.currency} {...props} block={block} single={single} />}
    </ViewBody>
  )
}

type Order = 'name' | 'group' | 'net_sales' | 'share' | 'orders' | 'units' | 'average' | 'customers' | 'margin' | 'change'

const ORDERS = options<SortOption<Order>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'share', label: 'Peso', noun: 'peso', type: 'number' },
  { id: 'orders', label: 'Pedidos', noun: 'pedidos', type: 'number' },
  { id: 'units', label: 'Unidades', noun: 'unidades', type: 'number' },
  { id: 'average', label: 'Importe medio', noun: 'importe medio', type: 'number' },
  { id: 'customers', label: 'Clientes', noun: 'clientes', type: 'number' },
], 'label', 'noun')

function CurrencyBlock({ block, single, ...props }: Props & { block: SalesBlock, single: boolean }) {
  const { kind } = props
  const { currency } = block
  const [shown, setShown] = useState(SHOWN)
  const { chosen, to } = useChosen()
  const wide = useScreen() === 'desktop'
  const withCompared = Boolean(block.compared)
  const withMargin = Boolean(block.margin)
  const withUnits = block.rows.some((row) => row.units !== undefined)
  const sort = useSort<Order>('orden', [
    { id: 'name', label: kind.column.label, noun: kind.column.noun, type: 'text' },
    ...(kind.group ? [{ id: 'group' as const, ...kind.group, type: 'text' as const }] : []),
    ...ORDERS.filter(({ id }) => withUnits || (id !== 'units' && id !== 'average')),
    ...(withMargin ? [MARGIN_SORT] : []), ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const sorted = sortRows(block.rows, sort, {
    name: (r) => r.name, group: (r) => r.group ?? null, net_sales: (r) => r.net_sales, share: (r) => r.share_pct, orders: (r) => r.orders,
    units: (r) => r.units ?? null, average: (r) => r.average ?? null, customers: (r) => r.customers,
    margin: (r) => r.margin?.margin ?? null, change: (r) => r.compared?.change ?? null,
  })
  // Lo elegido puede no tener ventas en el periodo nuevo: entonces, lo primero de la lista.
  // Sin sitio al lado, no hay ninguna elegida hasta que se entra en ella.
  const selected = !wide ? undefined : (chosen?.currency === currency ? sorted.find(({ key }) => key === chosen.key) : undefined) ?? sorted[0]
  const most = largest(block.rows)
  const headingId = `${kind.id}-${currency}`
  // Al lado de lo elegido solo cabe lo principal y lo que ordena la lista.
  const extra = (id: Order) => `num${sort.order === id ? '' : ' cell-extra'}`

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId} className={single ? 'visually-hidden' : undefined}>{kind.title(currency)}</h2>
      <ListTotal net={block.net_sales} currency={currency} compared={block.compared} margin={block.margin}
                 of={kind.total(block.rows)} />
      <ListAndDetail detail={selected && (
        <ChosenPanel {...props} currency={currency} id={selected.key} name={selected.fullName ?? selected.name} row={selected} />
      )} list={(
        <>
          <div className="table-wrap">
            <SortSelect sort={sort} what={kind.what(currency)} />
            <table className="table table-records only-main records-wide" data-order={sort.order}>
              <caption>{kind.caption(currency, sort.caption)}</caption>
              <thead>
                <tr>
                  <SortHeader sort={sort} id="name">{kind.column.label}</SortHeader>
                  <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
                  <SortHeader sort={sort} id="share">{t('Peso')}</SortHeader>
                  {withCompared && <ComparedHeaders sort={sort} />}
                  <SortHeader sort={sort} id="orders" className={extra('orders')}>{t('Pedidos')}</SortHeader>
                  {withUnits && <SortHeader sort={sort} id="units" className={extra('units')}>{t('Unidades')}</SortHeader>}
                  {withUnits && <SortHeader sort={sort} id="average" className={extra('average')}>{t('Importe medio')}</SortHeader>}
                  <SortHeader sort={sort} id="customers" className={extra('customers')}>{t('Clientes')}</SortHeader>
                  {withMargin && <MarginHeaders sort={sort} />}
                </tr>
              </thead>
              <tbody>
                {sorted.slice(0, shown).map((row) => (
                  <tr key={row.key} className={row === selected ? 'row-selected' : undefined}>
                    <td className="cell-title">
                      <PickLink to={to({ key: row.key, name: row.fullName ?? row.name, currency })} current={row === selected}>
                        {row.name}
                      </PickLink>
                      {(row.under ?? row.group) && <small className="cell-under">{row.under ?? row.group}</small>}
                    </td>
                    <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(row.net_sales)}</td>
                    <td data-label={t('Peso')}><ShareCell share={row.share_pct} most={most} /></td>
                    {withCompared && <ComparedCells compared={row.compared} />}
                    <td className={extra('orders')} data-label={t('Pedidos')}>{integer(row.orders)}</td>
                    {withUnits && <td className={extra('units')} data-label={t('Unidades')}>{quantity(row.units)}</td>}
                    {withUnits && <td className={extra('average')} data-label={t('Importe medio')}>{amount(row.average)}</td>}
                    <td className={extra('customers')} data-label={t('Clientes')}>{formatInteger(row.customers)}</td>
                    {withMargin && <MarginCells margin={row.margin} currency={currency} />}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {block.rows.length > shown && (
            <div>
              <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>{kind.more}</button>
            </div>
          )}
          {kind.exports(currency)}
        </>
      )} />
    </section>
  )
}

const integer = (value: number | null) => (value === null ? '—' : formatInteger(value))
const quantity = (value: string | null | undefined) => (value == null ? '—' : formatQuantity(value))
const amount = (value: string | null | undefined) => (value == null ? '—' : formatAmount(value))

function ChosenPanel({ company, period, kind, currency, id, name, row, granularity, onGranularity, alone }: Props & {
  currency: string, id: string, name: string
  /** Sin ella, no tiene ventas en el periodo. */
  row: SalesRow | undefined, alone?: boolean,
}) {
  const link = useScreenLink(company)
  const evolution = useQuery({
    queryKey: ['sales-evolution', company.id, kind.id, currency, id, period.from, period.to, granularity],
    queryFn: () => kind.evolution(id, currency, granularity),
    placeholderData: keepPreviousData,
  })
  // Mientras llega la de lo elegido, `data` es la de lo anterior: no puede ir bajo su nombre.
  const shown = evolution.data?.key === id ? evolution.data : undefined
  return (
    <PickedPanel name={name} alone={alone} busy={evolution.isFetching}>
      {row && <Figures figures={figuresOf(row, currency)} />}
      <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
        <EvolutionChart currency={currency} series={shown?.points && { points: shown.points }} period={period}
                        granularity={shown?.granularity as Granularity ?? granularity}
                        chosenGranularity={granularity} onGranularity={onGranularity} definition={undefined}
                        loading={evolution.isFetching} error={evolution.error} />
      </Suspense>
      <p className="picked-links">
        <span className="muted">{t('Ver solo sus ventas en')}</span>
        {kind.links.map(({ label, path, of }) => (
          <Link key={path} to={link(path, kind.filter(id))} aria-label={of(name)}>{label}</Link>
        ))}
      </p>
    </PickedPanel>
  )
}

function figuresOf(row: SalesRow, currency: string): Figure[] {
  const { margin } = row
  return [
    salesFigure(row.net_sales, currency, row.compared),
    { label: t('Pedidos'), value: integer(row.orders) },
    ...(row.average === undefined ? [] : [{ label: t('Importe medio'), value: row.average === null ? '—' : formatAmount(row.average, currency) }]),
    ...(row.units === undefined ? [] : [{ label: t('Unidades'), value: quantity(row.units) }]),
    { label: t('Clientes'), value: formatInteger(row.customers) },
    ...(row.share_pct === null ? [] : [{ label: t('Peso'), value: formatPercent(row.share_pct) }]),
    ...(margin?.margin_pct ? [{
      label: t('Margen'), value: formatPercent(margin.margin_pct),
      note: margin.coverage_pct && t('El {percent} de las ventas tiene coste.', { percent: formatPercent(margin.coverage_pct) }),
    }] : []),
  ]
}
