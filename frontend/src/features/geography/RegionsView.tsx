/**
 * Ventas por región, dentro de su país, y la evolución de una (InsightFlow.md §7.3, D56).
 * Es la otra vista de «Países», y como ella va por moneda y no calcula nada.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import { Loading } from '../../components/Loading'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import type { CompareQuery } from '../../api/client'
import type { Company, CurrencyRegions, RegionSales } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { formatAmount, formatCountry, formatDateRange, formatInteger } from '../../format'
import { ComparedCells, ComparedHeaders, ComparedLine, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { useScreenLink } from '../filters/kept'
import type { Granularity, Period } from '../panel/period'
import { Definitions } from './CountriesPage'
import { ShareCell } from './ShareCell'
import { t, options, tn } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

const SHOWN = 50

type Props = {
  company: Company, period: Period, compare: CompareQuery, granularity: Granularity, onGranularity: (g: Granularity) => void,
}

const id = (region: RegionSales) => JSON.stringify([region.country_key, region.key])
const name = (region: RegionSales) => `${region.region ?? t('Sin región')} (${formatCountry(region)})`

export function RegionsView({ company, period, compare, granularity, onGranularity }: Props) {
  const api = useApi()
  const regions = useQuery({
    queryKey: ['regions', company.id, period.from, period.to, compare],
    queryFn: () => api.listRegions(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const blocks = regions.data?.by_currency ?? []
  const anyRegion = blocks.some((block) => block.regions.some((r) => r.region !== null))

  if (regions.isPending) return <Loading shape="rows" text={t('Cargando regiones…')} />
  return (
    <>
      <ErrorMessage error={regions.error} />
      {regions.data && (
        <div className="stack" aria-busy={regions.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(regions.data.date_from, regions.data.date_to)}</strong>
          </p>
          <ComparisonNote comparison={regions.data.comparison} />
          {blocks.length === 0 && <div className="notice">{t('No hay ventas confirmadas en este periodo.')}</div>}
          {blocks.length > 0 && !anyRegion && (
            <div className="notice">
              {t('Las ventas de este periodo no traen región. Si el archivo de origen la tiene, indica su columna en el perfil al importar; para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
            </div>
          )}
          {anyRegion && blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {anyRegion && blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} compare={compare} block={block}
                           granularity={granularity} onGranularity={onGranularity} />
          ))}
          {anyRegion && <Definitions definitions={regions.data.definitions} />}
        </div>
      )}
    </>
  )
}

type RegionOrder = 'name' | 'country' | 'net_sales' | 'share' | 'orders' | 'customers' | 'change'

const REGION_ORDERS = options<SortOption<RegionOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'name', label: 'Región', noun: 'región', type: 'text' },
  { id: 'country', label: 'País', noun: 'país', type: 'text' },
  { id: 'share', label: 'Peso', noun: 'peso', type: 'number' },
  { id: 'orders', label: 'Pedidos', noun: 'pedidos', type: 'number' },
  { id: 'customers', label: 'Clientes', noun: 'clientes', type: 'number' },
], 'label', 'noun')

function CurrencyBlock({ company, period, compare, block, granularity, onGranularity }: Props & { block: CurrencyRegions }) {
  const link = useScreenLink(company)
  const api = useApi()
  const withCompared = Boolean(block.compared)
  const [chosen, setChosen] = useState<string | null>(null)
  const [shown, setShown] = useState(SHOWN)
  const sort = useSort<RegionOrder>('orden_regiones', withCompared ? [...REGION_ORDERS, CHANGE_SORT] : REGION_ORDERS, 'net_sales')
  const sorted = sortRows(block.regions, sort, {
    name: (r) => r.region, country: (r) => formatCountry(r), net_sales: (r) => r.net_sales,
    share: (r) => r.share_pct, orders: (r) => r.orders, customers: (r) => r.customers,
    change: (r) => r.compared?.change ?? null,
  })
  // Si la región elegida no tiene ventas en el periodo nuevo, se vuelve a la primera.
  const selected = block.regions.find((r) => id(r) === chosen) ?? block.regions[0]
  const evolution = useQuery({
    queryKey: ['region-evolution', company.id, block.currency, id(selected), period.from, period.to, granularity],
    queryFn: () => api.getRegionEvolution(company.id, period, block.currency,
                                          { country: selected.country_key, region: selected.key }, granularity),
    placeholderData: keepPreviousData,
  })
  // Mientras llega la de la región elegida, `data` es la de la anterior: no puede ir bajo su nombre.
  const received = evolution.data
  const evolutionShown = received?.country === selected.country_key && received.region === selected.key
    ? received : undefined
  const headingId = `regions-${block.currency}`

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId}>{t('Ventas por región en {currency}', { currency: block.currency })}</h2>
      <p className="muted small">{t('{amount} de ventas netas.', { amount: formatAmount(block.net_sales, block.currency) })}</p>
      <ComparedLine compared={block.compared} currency={block.currency} />
      <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
        <EvolutionChart
          currency={block.currency} title={t('Evolución de las ventas netas: {name}', { name: name(selected) })}
          series={evolutionShown} period={period}
          granularity={evolutionShown?.granularity as Granularity ?? granularity}
          chosenGranularity={granularity} onGranularity={onGranularity}
          definition={undefined} loading={evolution.isFetching} error={evolution.error} />
      </Suspense>
      <ExportButtons company={company} table="regions" what={t('regiones en {currency}', { currency: block.currency })}
                     scope={period} currency={block.currency} query={compare} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('regiones en {currency}', { currency: block.currency })} />
        <table className="table table-records records-wide">
          <caption>{t('Regiones con ventas en {currency}, {order}', { currency: block.currency, order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="name">{t('Región')}</SortHeader>
              <SortHeader sort={sort} id="country">{t('País')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
              {withCompared && <ComparedHeaders sort={sort} />}
              <SortHeader sort={sort} id="share">{t('Peso')}</SortHeader>
              <SortHeader sort={sort} id="orders" className="num">{t('Pedidos')}</SortHeader>
              <SortHeader sort={sort} id="customers" className="num">{t('Clientes')}</SortHeader>
              <th scope="col"><span className="visually-hidden">{t('Enlaces')}</span></th>
            </tr>
          </thead>
          <tbody>
            {sorted.slice(0, shown).map((r) => (
              <tr key={id(r)} className={r === selected ? 'row-selected' : undefined}>
                <td className="cell-title">
                  <button type="button" className="link-button" aria-pressed={r === selected}
                          aria-label={t('Ver la evolución de {name}', { name: name(r) })} onClick={() => setChosen(id(r))}>
                    {r.region ?? t('Sin región')}
                  </button>
                </td>
                <td>{formatCountry(r)}</td>
                <td className="num cell-main" data-unit={block.currency}>{formatAmount(r.net_sales)}</td>
                {withCompared && <ComparedCells compared={r.compared} />}
                <td data-label={t('Peso')}><ShareCell share={r.share_pct} /></td>
                <td className="num" data-label={t('Pedidos')}>{r.orders === null ? '—' : formatInteger(r.orders)}</td>
                <td className="num" data-label={t('Clientes')}>{formatInteger(r.customers)}</td>
                <td>
                  <Link to={link('/productos', { pais: r.country_key, region: r.key })}
                        aria-label={t('Productos de {name}', { name: name(r) })}>
                    {t('Productos')}
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {block.regions.length > shown && (
        <div>
          <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>
            {t('Ver más regiones')}
          </button>
        </div>
      )}
    </section>
  )
}
