/**
 * Pantalla «Países»: ventas por país, o por región (`?ver=regiones`, D56), y la
 * evolución de uno (InsightFlow.md §7.3, D36).
 *
 * Cada moneda va en su bloque, sin convertir ni sumar (D24). Las cifras y las
 * definiciones llegan de la API; aquí solo se elige el periodo y el país, y se da
 * formato. Cada país enlaza con sus productos («filtros por localización»).
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import type { Company, CountrySales, CurrencyCountries } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { SegmentedField } from '../../components/SegmentedField'
import { formatAmount, formatCountry, formatDateRange, formatInteger } from '../../format'
import { CompareField, ComparedCells, ComparedHeaders, ComparedLine, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { useRowComparison } from '../compare/useRowComparison'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, type Granularity, type Period, periodFromAddress } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { RegionsView } from './RegionsView'
import { ShareCell } from './ShareCell'
import '../panel/Panel.css'
import '../customers/Customers.css'
import './Analysis.css'
import { t, options, tn } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

export function CountriesPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>{t('Países')}</h1>
        <p className="muted">{t('Ventas confirmadas de {name} por país o por región, y la evolución de cada uno.', { name: company.name })}</p>
      </header>
      {coverage.isPending && <p className="muted">{t('Cargando…')}</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <CountriesBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        : <NoSales company={company} />)}
    </>
  )
}

const VIEWS = options([{ id: 'paises' as const, label: 'Países' }, { id: 'regiones' as const, label: 'Regiones' }], 'label')

function CountriesBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const [params, setParams] = useSearchParams()
  const byRegion = params.get('ver') === 'regiones'
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  const periodState = usePeriod({ first, last }, periodFromAddress(params) ?? 'last12m',
                                () => setChosenGranularity(null))
  const { period } = periodState
  const granularity = chosenGranularity ?? autoGranularity(period)

  return (
    <div className="stack panel">
      <FilterBar state={periodState} saved={<SavedViews company={company} screen="countries" period={periodState} />} view={(
        <SegmentedField label={t('Ver por')} options={VIEWS} value={byRegion ? 'regiones' : 'paises'}
                        onChange={(id) => setParams((old) => {
                          // El orden es de cada vista; el periodo y la comparación, de las dos.
                          const next = new URLSearchParams(old)
                          next.delete('orden')
                          if (id === 'regiones') next.set('ver', id)
                          else next.delete('ver')
                          return next
                        })} />
      )}>
        <CompareField period={period} />
      </FilterBar>
      {byRegion
        ? <RegionsView company={company} period={period} granularity={granularity}
                       onGranularity={setChosenGranularity} />
        : <CountriesView company={company} period={period} granularity={granularity}
                         onGranularity={setChosenGranularity} />}
    </div>
  )
}

function CountriesView({ company, period, granularity, onGranularity }: {
  company: Company, period: Period, granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const { query: compare } = useRowComparison()
  const countries = useQuery({
    queryKey: ['countries', company.id, period.from, period.to, compare],
    queryFn: () => api.listCountries(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const blocks = countries.data?.by_currency ?? []

  return (
    <>
      <ErrorMessage error={countries.error} />
      {countries.data && (
        <div className="stack" aria-busy={countries.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(countries.data.date_from, countries.data.date_to)}</strong>
          </p>
          <ComparisonNote comparison={countries.data.comparison} />
          {blocks.length === 0 && <div className="notice">{t('No hay ventas confirmadas en este periodo.')}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} block={block}
                           granularity={granularity} onGranularity={onGranularity} />
          ))}
          <Definitions definitions={countries.data.definitions} />
        </div>
      )}
    </>
  )
}

function CurrencyBlock({ company, period, block, granularity, onGranularity }: {
  company: Company, period: Period, block: CurrencyCountries,
  granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const { query: compare } = useRowComparison()
  const [chosen, setChosen] = useState<string | null>(null)
  // Si el país elegido no tiene ventas en el periodo nuevo, se vuelve al primero.
  const selected = block.countries.find((c) => c.key === chosen) ?? block.countries[0]
  const evolution = useQuery({
    queryKey: ['country-evolution', company.id, block.currency, selected?.key, period.from, period.to, granularity],
    queryFn: () => api.getCountryEvolution(company.id, period, block.currency, selected!.key, granularity),
    enabled: selected !== undefined,
    placeholderData: keepPreviousData,
  })
  // Mientras llega la del país elegido, `data` es la del anterior: no puede ir bajo su nombre.
  const shown = evolution.data?.country === selected?.key ? evolution.data : undefined
  const headingId = `countries-${block.currency}`

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId}>{t('Ventas por país en {currency}', { currency: block.currency })}</h2>
      <p className="muted small">
        {tn('{n} país', '{n} países', { n: block.countries.length })} ·
        {' '}{t('{amount} de ventas netas.', { amount: formatAmount(block.net_sales, block.currency) })}
      </p>
      <ComparedLine compared={block.compared} currency={block.currency} />
      {selected && (
        <Suspense fallback={<div className="card chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
          <EvolutionChart
            currency={block.currency} title={t('Evolución de las ventas netas: {name}', { name: formatCountry(selected) })}
            series={shown} period={period} granularity={shown?.granularity as Granularity ?? granularity}
            chosenGranularity={granularity} onGranularity={onGranularity}
            definition={undefined} loading={evolution.isFetching} error={evolution.error} />
        </Suspense>
      )}
      <ExportButtons company={company} table="countries" what={t('países en {currency}', { currency: block.currency })}
                     scope={period} currency={block.currency} query={compare} />
      <CountryTable company={company} block={block} selected={selected?.key} onSelect={setChosen} />
    </section>
  )
}

type CountryOrder = 'name' | 'net_sales' | 'share' | 'orders' | 'customers' | 'change'

const COUNTRY_ORDERS = options<SortOption<CountryOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'name', label: 'País', noun: 'país', type: 'text' },
  { id: 'share', label: 'Peso', noun: 'peso', type: 'number' },
  { id: 'orders', label: 'Pedidos', noun: 'pedidos', type: 'number' },
  { id: 'customers', label: 'Clientes', noun: 'clientes', type: 'number' },
], 'label', 'noun')

function CountryTable({ company, block, selected, onSelect }: {
  company: Company, block: CurrencyCountries, selected: string | undefined, onSelect: (key: string) => void,
}) {
  const withCompared = Boolean(block.compared)
  const sort = useSort<CountryOrder>('orden', withCompared ? [...COUNTRY_ORDERS, CHANGE_SORT] : COUNTRY_ORDERS, 'net_sales')
  const countries = sortRows(block.countries, sort, {
    name: (c) => formatCountry(c), net_sales: (c) => c.net_sales, share: (c) => c.share_pct,
    orders: (c) => c.orders, customers: (c) => c.customers,
    change: (c) => c.compared?.change ?? null,
  })
  return (
    <div className="table-wrap">
      <SortSelect sort={sort} what={t('países en {currency}', { currency: block.currency })} />
      <table className="table table-records records-wide">
        <caption>{t('Países con ventas en {currency}, {order}', { currency: block.currency, order: sort.caption })}</caption>
        <thead>
          <tr>
            <SortHeader sort={sort} id="name">{t('País')}</SortHeader>
            <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
            {withCompared && <ComparedHeaders sort={sort} />}
            <SortHeader sort={sort} id="share">{t('Peso')}</SortHeader>
            <SortHeader sort={sort} id="orders" className="num">{t('Pedidos')}</SortHeader>
            <SortHeader sort={sort} id="customers" className="num">{t('Clientes')}</SortHeader>
            <th scope="col"><span className="visually-hidden">{t('Productos')}</span></th>
          </tr>
        </thead>
        <tbody>
          {countries.map((c) => (
            <CountryRow key={c.key} company={company} country={c} currency={block.currency}
                        selected={c.key === selected} onSelect={onSelect} />
          ))}
        </tbody>
      </table>
    </div>
  )
}

function CountryRow({ company, country, currency, selected, onSelect }: {
  company: Company, country: CountrySales, currency: string, selected: boolean, onSelect: (key: string) => void,
}) {
  const name = formatCountry(country)
  const products = new URLSearchParams({ pais: country.key })
  return (
    <tr className={selected ? 'row-selected' : undefined}>
      <td className="cell-title">
        <button type="button" className="link-button" aria-pressed={selected}
                aria-label={t('Ver la evolución de {name}', { name })} onClick={() => onSelect(country.key)}>
          {name}
        </button>
        {country.country_code === null && country.country_label !== null && (
          <span className="badge badge-muted">{t('sin código ISO')}</span>
        )}
      </td>
      <td className="num cell-main" data-unit={currency}>{formatAmount(country.net_sales)}</td>
      {country.compared && <ComparedCells compared={country.compared} />}
      <td data-label={t('Peso')}><ShareCell share={country.share_pct} /></td>
      <td className="num" data-label={t('Pedidos')}>{country.orders === null ? '—' : formatInteger(country.orders)}</td>
      <td className="num" data-label={t('Clientes')}>{formatInteger(country.customers)}</td>
      <td>
        <Link to={`/empresas/${company.id}/productos?${products}`} aria-label={t('Productos de {name}', { name })}>
          {t('Productos')}
        </Link>
      </td>
    </tr>
  )
}

/** Las definiciones de la API, plegadas al final (§7.1: cada cifra dice cómo se calcula). */
export function Definitions({ definitions }: { definitions: Record<string, string> }) {
  return (
    <details className="card definitions">
      <summary>{t('¿Cómo se calcula?')}</summary>
      <ul>
        {Object.entries(definitions).map(([key, text]) => <li key={key}>{text}</li>)}
      </ul>
    </details>
  )
}
