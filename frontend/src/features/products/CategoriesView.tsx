/**
 * Ventas por categoría, la evolución de una y la comparación de varias (InsightFlow.md
 * §7.2, D54 y D55). Es la otra vista de «Productos», con su mismo filtro por país y región.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { useApi } from '../../api/context'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import type { CategorySales, Company, CurrencyCategories } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { formatAmount, formatDateRange, formatInteger, formatQuantity } from '../../format'
import { ComparedCells, ComparedHeaders, ComparedLine, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { useRowComparison } from '../compare/useRowComparison'
import { Definitions } from '../geography/CountriesPage'
import { PlaceSummary } from '../geography/PlaceFilter'
import { ShareCell } from '../geography/ShareCell'
import { noSalesMessage, type Scope } from '../geography/usePlace'
import { MarginCells, MarginHeaders, MarginLine } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'
import type { Granularity } from '../panel/period'
import { CompareCell, CompareStatus } from './CompareControls'
import { useCompared } from './useCompared'
import { t, options, tn } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))
const ComparisonChart = lazy(() => import('./ComparisonChart').then((m) => ({ default: m.ComparisonChart })))

const SHOWN = 50

type Props = {
  company: Company, period: Scope, granularity: Granularity,
  onGranularity: (g: Granularity) => void,
}

const label = (category: CategorySales) => category.category ?? t('Sin categoría')

export function CategoriesView({ company, period, granularity, onGranularity }: Props) {
  const api = useApi()
  const { query: compare } = useRowComparison()
  const categories = useQuery({
    queryKey: ['categories', company.id, period, compare],
    queryFn: () => api.listCategories(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const blocks = categories.data?.by_currency ?? []
  const anyCategory = blocks.some((block) => block.categories.some((c) => c.category !== null))

  if (categories.isPending) return <p className="muted">{t('Cargando categorías…')}</p>
  return (
    <>
      <ErrorMessage error={categories.error} />
      {categories.data && (
        <div className="stack" aria-busy={categories.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(categories.data.date_from, categories.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={period} />
          </p>
          <ComparisonNote comparison={categories.data.comparison} />
          {blocks.length === 0 && <div className="notice">{noSalesMessage(period)}</div>}
          {blocks.length > 0 && !anyCategory && (
            <div className="notice">
              {t('Las ventas de este periodo no traen categoría. Si el archivo de origen la tiene, indica su columna en el perfil al importar; para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
            </div>
          )}
          {anyCategory && blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {anyCategory && blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period}
                           block={block} granularity={granularity} onGranularity={onGranularity} />
          ))}
          {anyCategory && <Definitions definitions={categories.data.definitions} />}
        </div>
      )}
    </>
  )
}

type CategoryOrder = 'name' | 'products' | 'units' | 'net_sales' | 'share' | 'margin' | 'change'

const CATEGORY_ORDERS = options<SortOption<CategoryOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'name', label: 'Categoría', noun: 'categoría', type: 'text' },
  { id: 'products', label: 'Productos', noun: 'productos', type: 'number' },
  { id: 'units', label: 'Unidades', noun: 'unidades', type: 'number' },
  { id: 'share', label: 'Peso', noun: 'peso', type: 'number' },
], 'label', 'noun')

function CurrencyBlock({ company, period, block, granularity, onGranularity }: Props & {
  block: CurrencyCategories,
}) {
  const api = useApi()
  const [chosen, setChosen] = useState<string | null>(null)
  const [shown, setShown] = useState(SHOWN)
  const withMargin = Boolean(block.margin)
  const withCompared = Boolean(block.compared)
  const { query: compare } = useRowComparison()
  const sort = useSort<CategoryOrder>('orden_categorias', [
    ...CATEGORY_ORDERS, ...(withMargin ? [MARGIN_SORT] : []), ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const sorted = sortRows(block.categories, sort, {
    name: (c) => c.category, products: (c) => c.products, units: (c) => c.units,
    net_sales: (c) => c.net_sales, share: (c) => c.share_pct, margin: (c) => c.margin?.margin ?? null,
    change: (c) => c.compared?.change ?? null,
  })
  const compared = useCompared()
  const comparing = compared.items.length >= 2
  const selected = block.categories.find((c) => c.key === chosen) ?? block.categories[0]
  const keys = comparing ? compared.items.map((item) => item.key) : selected ? [selected.key] : []
  const evolution = useQuery({
    queryKey: ['category-comparison', company.id, block.currency, keys, period, granularity],
    queryFn: () => api.compareCategories(company.id, period, block.currency, keys, granularity),
    enabled: keys.length > 0,
    placeholderData: keepPreviousData,
  })
  const slots = new Map(compared.items.map((item) => [item.key, item.slot]))
  // Una categoría elegida puede no tener ventas en el periodo nuevo: su clave ya es su texto.
  const labels = new Map(block.categories.map((c) => [c.key, label(c)]))
  const nameOf = (key: string) => labels.get(key) ?? (key === 'none' ? t('Sin categoría') : key.replace(/^label:/, ''))
  const received = evolution.data?.categories ?? []
  const headingId = `categories-${block.currency}`

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId}>{t('Categorías en {currency}', { currency: block.currency })}</h2>
      <p className="muted small">
        {t('{amount} de ventas netas.', { amount: formatAmount(block.net_sales, block.currency) })}{' '}
        {t('No incluyen los descuentos ({discounts}), que no son de ningún producto.',
           { discounts: formatAmount(block.discounts, block.currency) })}
      </p>
      <ComparedLine compared={block.compared} currency={block.currency} />
      <MarginLine margin={block.margin} currency={block.currency} />
      <Suspense fallback={<div className="card chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
        {comparing && (
          <ComparisonChart
            currency={block.currency} title={t('Comparación de las ventas netas')}
            series={received.filter((c) => slots.has(c.key)).map((c) => (
              { key: c.key, slot: slots.get(c.key)!, label: nameOf(c.key), points: c.points }))}
            period={period} granularity={evolution.data?.granularity as Granularity ?? granularity}
            chosenGranularity={granularity} onGranularity={onGranularity}
            loading={evolution.isFetching} error={evolution.error} />
        )}
        {!comparing && selected && (
          <EvolutionChart
            currency={block.currency} title={t('Evolución de las ventas netas: {name}', { name: label(selected) })}
            series={received.find((c) => c.key === selected.key)} period={period}
            granularity={evolution.data?.granularity as Granularity ?? granularity}
            chosenGranularity={granularity} onGranularity={onGranularity} definition={undefined}
            loading={evolution.isFetching} error={evolution.error} />
        )}
      </Suspense>
      <CompareStatus compared={compared} one="category" />
      <ExportButtons company={company} table="categories" what={t('categorías en {currency}', { currency: block.currency })}
                     scope={period} currency={block.currency} query={compare} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('categorías en {currency}', { currency: block.currency })} />
        <table className={withMargin || withCompared ? 'table table-records records-wide' : 'table table-records'}>
          <caption>{t('Categorías en {currency}, {order}', { currency: block.currency, order: sort.caption })}</caption>
          <thead>
            <tr>
              <th scope="col">{t('Comparar')}</th>
              <SortHeader sort={sort} id="name">{t('Categoría')}</SortHeader>
              <SortHeader sort={sort} id="products" className="num">{t('Productos')}</SortHeader>
              <SortHeader sort={sort} id="units" className="num">{t('Unidades')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
              <SortHeader sort={sort} id="share">{t('Peso')}</SortHeader>
              {withCompared && <ComparedHeaders sort={sort} />}
              {withMargin && <MarginHeaders sort={sort} />}
            </tr>
          </thead>
          <tbody>
            {sorted.slice(0, shown).map((c) => {
              const isSelected = !comparing && c.key === selected?.key
              return (
                <tr key={c.key} className={isSelected ? 'row-selected' : undefined}>
                  <CompareCell compared={compared} id={c.key} label={label(c)} />
                  <td className="cell-title">
                    <button type="button" className="link-button" aria-pressed={isSelected}
                            aria-label={t('Ver la evolución de {name}', { name: label(c) })}
                            onClick={() => { setChosen(c.key); compared.clear() }}>
                      {label(c)}
                    </button>
                  </td>
                  <td className="num" data-label={t('Productos')}>{formatInteger(c.products)}</td>
                  <td className="num" data-label={t('Unidades')}>{c.units === null ? '—' : formatQuantity(c.units)}</td>
                  <td className="num cell-main" data-unit={block.currency}>{formatAmount(c.net_sales)}</td>
                  <td data-label={t('Peso')}><ShareCell share={c.share_pct} /></td>
                  {withCompared && <ComparedCells compared={c.compared} />}
                  {withMargin && <MarginCells margin={c.margin} currency={block.currency} />}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {block.categories.length > shown && (
        <div>
          <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>
            {t('Ver más categorías')}
          </button>
        </div>
      )}
    </section>
  )
}
