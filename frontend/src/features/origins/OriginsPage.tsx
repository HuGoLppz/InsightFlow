/**
 * Pantalla «Tiendas, marcas y pagos»: ventas por tienda, canal, vendedor, proveedor o marca
 * (`?ver=`, D80 y D105) y la evolución de uno. Tiene la estructura de «Países»: cada moneda en su bloque (D24) y todas
 * las cifras de la API. Solo salen las pestañas de los datos que tiene la empresa.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CurrencyOrigins, Dimension, OriginSales } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { SegmentedField } from '../../components/SegmentedField'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import { formatAmount, formatDateRange, formatInteger, formatQuantity } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { ShareCell } from '../geography/ShareCell'
import { MarginCells, MarginHeaders, MarginLine } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'
import { CompareField, ComparedCells, ComparedHeaders, ComparedLine, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { useRowComparison } from '../compare/useRowComparison'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, type Granularity, type Period, periodFromAddress } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { DIMENSIONS, originName, type DimensionInfo } from './dimensions'
import { useOriginValues } from './useOriginValues'
import '../panel/Panel.css'
import '../customers/Customers.css'
import '../geography/Analysis.css'
import { t, options, tn } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

export function OriginsPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })
  const values = useOriginValues(company)
  const found = values.data?.dimensions.map((d) => d.dimension) ?? []
  const available = DIMENSIONS.filter((d) => found.includes(d.id))
  const error = coverage.error ?? values.error

  return (
    <>
      <header className="page-header">
        <h1>{t('Tiendas, marcas y pagos')}</h1>
        <p className="muted">
          {t('Ventas confirmadas de {name} por tienda, vendedor, marca y otros datos de tu archivo, y la evolución de cada uno.',
             { name: company.name })}
        </p>
      </header>
      {(coverage.isPending || values.isPending) && <p className="muted">{t('Cargando…')}</p>}
      <ErrorMessage error={error} />
      {coverage.data && values.data && (coverage.data.first_day && coverage.data.last_day
        ? (available.length > 0
          ? <OriginsBody company={company} first={coverage.data.first_day} last={coverage.data.last_day}
                         available={available} />
          : <NoOrigins />)
        : <NoSales company={company} />)}
    </>
  )
}

function NoOrigins() {
  return (
    <div className="card empty-state">
      <h2>{t('Tus ventas no traen tienda, vendedor, marca ni otros datos para compararlas')}</h2>
      <p className="muted">
        {t('Si tu archivo los tiene, indica sus columnas al importarlo, en el perfil. Para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
      </p>
    </div>
  )
}

function OriginsBody({ company, first, last, available }: {
  company: Company, first: string, last: string, available: DimensionInfo[],
}) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const info = available.find((d) => d.param === params.get('ver')) ?? available[0]
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  const periodState = usePeriod({ first, last }, periodFromAddress(params) ?? 'last12m',
                                () => setChosenGranularity(null))
  const { period } = periodState
  const granularity = chosenGranularity ?? autoGranularity(period)
  const { query: compare } = useRowComparison()
  const origins = useQuery({
    queryKey: ['origins', company.id, info.id, period.from, period.to, compare],
    queryFn: () => api.listOrigins(company.id, period, info.id, compare),
    placeholderData: keepPreviousData,
  })
  // Al cambiar de pestaña, `data` es un momento la de la anterior: no va bajo este nombre.
  const data = origins.data?.dimension === info.id ? origins.data : undefined
  const blocks = data?.by_currency ?? []

  return (
    <div className="stack panel">
      <FilterBar state={periodState} saved={<SavedViews company={company} screen="origins" period={periodState} />} view={available.length > 1 && (
        <SegmentedField label={t('Ver por')} options={available.map((d) => ({ id: d.param, label: d.plural }))}
                        value={info.param} onChange={(id) => setParams((old) => {
                          const next = new URLSearchParams(old)
                          next.delete('orden')
                          next.set('ver', id)
                          return next
                        })} />
      )}>
        <CompareField period={period} />
      </FilterBar>
      <ErrorMessage error={origins.error} />
      {data && (
        <div className="stack" aria-busy={origins.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(data.date_from, data.date_to)}</strong>
          </p>
          <ComparisonNote comparison={data.comparison} />
          {blocks.length === 0 && <div className="notice">{t('No hay ventas confirmadas en este periodo.')}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {blocks.map((block) => (
            <CurrencyBlock key={`${info.id}-${block.currency}`} company={company} info={info} period={period}
                           block={block} granularity={granularity} onGranularity={setChosenGranularity} />
          ))}
          <Definitions definitions={data.definitions} />
        </div>
      )}
    </div>
  )
}

function CurrencyBlock({ company, info, period, block, granularity, onGranularity }: {
  company: Company, info: DimensionInfo, period: Period, block: CurrencyOrigins,
  granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const { query: compare } = useRowComparison()
  const [chosen, setChosen] = useState<string | null>(null)
  const selected = block.origins.find((o) => o.key === chosen) ?? block.origins[0]
  // La evolución es la del panel, limitada a este valor.
  const evolution = useQuery({
    queryKey: ['origin-evolution', company.id, info.id, selected?.key, period.from, period.to, granularity],
    queryFn: () => api.getEvolution(company.id, { ...period, [info.id]: selected!.key }, granularity),
    enabled: selected !== undefined,
  })
  const name = (origin: OriginSales) => originName(info, origin.key, origin.name)
  const headingId = `origins-${block.currency}`
  const count = block.origins.filter((o) => o.name !== null).length

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId}>{info.salesBy(block.currency)}</h2>
      <p className="muted small">
        {info.count(count)} ·
        {' '}{t('{amount} de ventas netas.', { amount: formatAmount(block.net_sales, block.currency) })}
      </p>
      <ComparedLine compared={block.compared} currency={block.currency} />
      <MarginLine margin={block.margin} currency={block.currency} />
      {selected && (
        <Suspense fallback={<div className="card chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
          <EvolutionChart
            currency={block.currency} title={t('Evolución de las ventas netas: {name}', { name: name(selected) })}
            series={evolution.data?.series.find((s) => s.currency === block.currency)} period={period}
            granularity={evolution.data?.granularity as Granularity ?? granularity}
            chosenGranularity={granularity} onGranularity={onGranularity}
            definition={undefined} loading={evolution.isFetching} error={evolution.error} />
        </Suspense>
      )}
      <ExportButtons company={company} table="origins" what={info.listIn(block.currency)}
                     scope={period} currency={block.currency} query={{ dimension: info.id as Dimension, ...compare }} />
      <OriginTable company={company} info={info} block={block} selected={selected?.key} onSelect={setChosen} />
    </section>
  )
}

type Order = 'name' | 'net_sales' | 'share' | 'orders' | 'units' | 'average' | 'customers' | 'margin' | 'change'

const LINKS = options([
  { label: 'Panel', path: '', of: (name: string) => t('Panel de {name}', { name }) },
  { label: 'Productos', path: '/productos', of: (name: string) => t('Productos de {name}', { name }) },
  { label: 'Clientes', path: '/clientes', of: (name: string) => t('Clientes de {name}', { name }) },
], 'label')

function OriginTable({ company, info, block, selected, onSelect }: {
  company: Company, info: DimensionInfo, block: CurrencyOrigins, selected: string | undefined,
  onSelect: (key: string) => void,
}) {
  const withMargin = Boolean(block.margin)
  const withCompared = Boolean(block.compared)
  const orders: SortOption<Order>[] = [
    { id: 'net_sales', label: t('Ventas netas'), noun: t('ventas netas'), type: 'number' },
    { id: 'name', label: info.label, noun: info.with, type: 'text' },
    { id: 'share', label: t('Peso'), noun: t('peso'), type: 'number' },
    { id: 'orders', label: t('Pedidos'), noun: t('pedidos'), type: 'number' },
    { id: 'units', label: t('Unidades'), noun: t('unidades'), type: 'number' },
    { id: 'average', label: t('Importe medio'), noun: t('importe medio'), type: 'number' },
    { id: 'customers', label: t('Clientes'), noun: t('clientes'), type: 'number' },
  ]
  const sort = useSort<Order>('orden', [...orders, ...(withMargin ? [MARGIN_SORT] : []),
                                        ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const rows = sortRows(block.origins, sort, {
    name: (o) => originName(info, o.key, o.name), net_sales: (o) => o.net_sales, share: (o) => o.share_pct,
    orders: (o) => o.orders, units: (o) => o.units, average: (o) => o.average_order_value,
    customers: (o) => o.customers, margin: (o) => o.margin?.margin ?? null,
    change: (o) => o.compared?.change ?? null,
  })

  return (
    <div className="table-wrap">
      <SortSelect sort={sort} what={info.listIn(block.currency)} />
      <table className="table table-records records-wide origins-table">
        <caption>{info.caption(block.currency, sort.caption)}</caption>
        <thead>
          <tr>
            <SortHeader sort={sort} id="name">{info.label}</SortHeader>
            <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
            {withCompared && <ComparedHeaders sort={sort} />}
            <SortHeader sort={sort} id="share">{t('Peso')}</SortHeader>
            <SortHeader sort={sort} id="orders" className="num">{t('Pedidos')}</SortHeader>
            <SortHeader sort={sort} id="units" className="num">{t('Unidades')}</SortHeader>
            <SortHeader sort={sort} id="average" className="num">{t('Importe medio')}</SortHeader>
            <SortHeader sort={sort} id="customers" className="num">{t('Clientes')}</SortHeader>
            {withMargin && <MarginHeaders sort={sort} />}
          </tr>
        </thead>
        <tbody>
          {rows.map((o) => {
            const name = originName(info, o.key, o.name)
            const filter = new URLSearchParams({ [info.param]: o.key })
            return (
              <tr key={o.key} className={o.key === selected ? 'row-selected' : undefined}>
                <td className="cell-title">
                  <button type="button" className="link-button" aria-pressed={o.key === selected}
                          aria-label={t('Ver la evolución de {name}', { name })} onClick={() => onSelect(o.key)}>
                    {name}
                  </button>
                  <span className="origin-links">
                    {LINKS.map((link) => (
                      <Link key={link.path} to={`/empresas/${company.id}${link.path}?${filter}`}
                            aria-label={link.of(name)}>
                        {link.label}
                      </Link>
                    ))}
                  </span>
                </td>
                <td className="num cell-main" data-unit={block.currency}>{formatAmount(o.net_sales)}</td>
                {withCompared && <ComparedCells compared={o.compared} />}
                <td data-label={t('Peso')}><ShareCell share={o.share_pct} /></td>
                <td className="num" data-label={t('Pedidos')}>{o.orders === null ? '—' : formatInteger(o.orders)}</td>
                <td className="num" data-label={t('Unidades')}>{o.units === null ? '—' : formatQuantity(o.units)}</td>
                <td className="num" data-label={t('Importe medio')}>
                  {o.average_order_value === null ? '—' : formatAmount(o.average_order_value)}
                </td>
                <td className="num" data-label={t('Clientes')}>{formatInteger(o.customers)}</td>
                {withMargin && <MarginCells margin={o.margin} currency={block.currency} />}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
