/**
 * Ventas por categoría, la evolución de una y la comparación de varias (InsightFlow.md
 * §7.2, D54 y D55). Es la otra vista de «Productos», con su mismo filtro por país y región.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { useApi } from '../../api/context'
import { Loading } from '../../components/Loading'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import type { CompareQuery } from '../../api/client'
import type { CategorySales, Company, CurrencyCategories } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { useScreen } from '../../components/useScreen'
import { currencySign, formatAmount, formatInteger, formatPercent, formatQuantity } from '../../format'
import { ComparedCells, ComparedHeaders } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { ShareCell } from '../geography/ShareCell'
import { largest } from '../geography/shares'
import type { Scope } from '../geography/usePlace'
import { MarginCells, MarginHeaders } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'
import type { Granularity } from '../panel/period'
import { CompareCell, CompareStatus } from './CompareControls'
import { usePicked, type Picked } from './picked'
import { salesFigure } from './figures'
import { Figures, ListAndDetail, PickedPanel, PickLink } from './PickedLayout'
import { useCompared } from './useCompared'
import { ListTotal, ViewBody } from './ViewBody'
import { t, options, tn } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))
const ComparisonChart = lazy(() => import('./ComparisonChart').then((m) => ({ default: m.ComparisonChart })))

const SHOWN = 25

type Props = {
  company: Company, period: Scope, compare: CompareQuery, granularity: Granularity,
  onGranularity: (g: Granularity) => void,
}

const label = (category: CategorySales) => category.category ?? t('Sin categoría')

export function CategoriesView(props: Props) {
  const { company, period, compare } = props
  const api = useApi()
  const categories = useQuery({
    queryKey: ['categories', company.id, period, compare],
    queryFn: () => api.listCategories(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const anyCategory = categories.data?.by_currency.some((block) => block.categories.some((c) => c.category !== null))

  if (categories.isPending) return <Loading shape="rows" text={t('Cargando categorías…')} />
  return (
    <>
      <ErrorMessage error={categories.error} />
      {categories.data && (
        <ViewBody company={company} period={period} data={categories.data} busy={categories.isFetching}
                  missing={!anyCategory && (
                    <div className="notice">
                      {t('Las ventas de este periodo no traen categoría. Si el archivo de origen la tiene, indica su columna en el perfil al importar; para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
                    </div>
                  )}>
          {(block, single) => <CurrencyBlock key={block.currency} {...props} block={block} single={single} />}
        </ViewBody>
      )}
    </>
  )
}

/** Una categoría en su propia página: sus cifras son las de la lista. */
export function CategoryPage({ company, period, compare, granularity, onGranularity, picked }: Props & { picked: Picked }) {
  const api = useApi()
  const categories = useQuery({
    queryKey: ['categories', company.id, period, compare],
    queryFn: () => api.listCategories(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const block = categories.data?.by_currency.find((b) => b.currency === picked.currency)
  return (
    <>
      <ErrorMessage error={categories.error} />
      <CategoryPanel alone company={company} period={period} currency={picked.currency} id={picked.key}
                     category={block?.categories.find((c) => c.key === picked.key)}
                     name={picked.name ?? nameless(picked.key)} granularity={granularity} onGranularity={onGranularity} />
    </>
  )
}

/** Una categoría elegida puede no tener ventas en el periodo nuevo: su clave ya es su texto. */
const nameless = (key: string) => (key === 'none' ? t('Sin categoría') : key.replace(/^label:/, ''))

function CategoryPanel({ company, period, currency, id, category, name, granularity, onGranularity, alone }: {
  company: Company, period: Scope, currency: string, id: string, category: CategorySales | undefined, name: string,
  granularity: Granularity, onGranularity: (g: Granularity) => void, alone?: boolean,
}) {
  const api = useApi()
  const evolution = useQuery({
    queryKey: ['category-comparison', company.id, currency, [id], period, granularity],
    queryFn: () => api.compareCategories(company.id, period, currency, [id], granularity),
    placeholderData: keepPreviousData,
  })
  return (
    <PickedPanel name={name} alone={alone} busy={evolution.isFetching}>
      {category && (
        <Figures figures={[
          salesFigure(category.net_sales, currency, category.compared),
          { label: t('Unidades'), value: category.units === null ? '—' : formatQuantity(category.units) },
          { label: t('Productos'), value: formatInteger(category.products) },
          { label: t('Peso'), value: category.share_pct === null ? '—' : formatPercent(category.share_pct) },
        ]} />
      )}
      <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
        <EvolutionChart
          currency={currency} series={evolution.data?.categories.find((c) => c.key === id)} period={period}
          granularity={evolution.data?.granularity as Granularity ?? granularity}
          chosenGranularity={granularity} onGranularity={onGranularity} definition={undefined}
          loading={evolution.isFetching} error={evolution.error} />
      </Suspense>
    </PickedPanel>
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

function CurrencyBlock({ company, period, compare, block, single, granularity, onGranularity }: Props & {
  block: CurrencyCategories, single: boolean,
}) {
  const api = useApi()
  const [shown, setShown] = useState(SHOWN)
  const withMargin = Boolean(block.margin)
  const withCompared = Boolean(block.compared)
  const sort = useSort<CategoryOrder>('orden', [
    ...CATEGORY_ORDERS, ...(withMargin ? [MARGIN_SORT] : []), ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const sorted = sortRows(block.categories, sort, {
    name: (c) => c.category, products: (c) => c.products, units: (c) => c.units,
    net_sales: (c) => c.net_sales, share: (c) => c.share_pct, margin: (c) => c.margin?.margin ?? null,
    change: (c) => c.compared?.change ?? null,
  })
  const { of, to } = usePicked()
  const compared = useCompared()
  const comparing = compared.items.length >= 2
  const keys = compared.items.map((item) => item.key)
  const evolution = useQuery({
    queryKey: ['category-comparison', company.id, block.currency, keys, period, granularity],
    queryFn: () => api.compareCategories(company.id, period, block.currency, keys, granularity),
    enabled: comparing,
    placeholderData: keepPreviousData,
  })
  const slots = new Map(compared.items.map((item) => [item.key, item.slot]))
  const labels = new Map(block.categories.map((c) => [c.key, label(c)]))
  const nameOf = (key: string) => labels.get(key) ?? nameless(key)
  // Sin sitio al lado, no hay ninguna elegida hasta que se entra en ella.
  const beside = useScreen() === 'desktop'
  const selected = comparing ? undefined : of('categoria', block.currency)?.key ?? (beside ? sorted[0]?.key : undefined)
  const most = largest(block.categories)
  const headingId = `categories-${block.currency}`
  const comparison = comparing && (
    <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
      <ComparisonChart
        currency={block.currency} title={t('Comparación de las ventas netas')}
        series={(evolution.data?.categories ?? []).filter((c) => slots.has(c.key)).map((c) => (
          { key: c.key, slot: slots.get(c.key)!, label: nameOf(c.key), points: c.points }))}
        period={period} granularity={evolution.data?.granularity as Granularity ?? granularity}
        chosenGranularity={granularity} onGranularity={onGranularity}
        loading={evolution.isFetching} error={evolution.error} />
    </Suspense>
  )

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId} className={single ? 'visually-hidden' : undefined}>{t('Categorías en {currency}', { currency: block.currency })}</h2>
      <ListTotal net={block.net_sales} currency={block.currency} compared={block.compared} margin={block.margin}
                 of={tn('de ventas netas en {n} categoría.', 'de ventas netas en {n} categorías.',
                        { n: block.categories.filter((c) => c.category !== null).length })}
                 without={t('No incluyen los descuentos ({discounts}), que no son de ningún producto.',
                            { discounts: formatAmount(block.discounts, block.currency) })} />
      <ListAndDetail compared={comparison} detail={selected && (
        <CategoryPanel company={company} period={period} currency={block.currency} id={selected}
                       category={block.categories.find((c) => c.key === selected)} name={nameOf(selected)}
                       granularity={granularity} onGranularity={onGranularity} />
      )} list={(
        <>
      <CompareStatus compared={compared} one="category" />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('categorías en {currency}', { currency: block.currency })} />
        <table className={`table table-records only-main ${withMargin || withCompared ? 'records-wide' : ''}`} data-order={sort.order}>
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
              const isSelected = c.key === selected
              return (
                <tr key={c.key} className={isSelected ? 'row-selected' : undefined}>
                  <CompareCell compared={compared} id={c.key} label={label(c)} />
                  <td className="cell-title">
                    <PickLink to={to('categoria', c.key, c.category, block.currency)} current={isSelected}
                              onPick={compared.clear}>{label(c)}</PickLink>
                  </td>
                  <td className="num cell-count" data-label={t('Productos')}>{formatInteger(c.products)}</td>
                  <td className="num" data-label={t('Unidades')}>{c.units === null ? '—' : formatQuantity(c.units)}</td>
                  <td className="num cell-main" data-unit={currencySign(block.currency)}>{formatAmount(c.net_sales)}</td>
                  <td data-label={t('Peso')}><ShareCell share={c.share_pct} most={most} /></td>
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
      <ExportButtons company={company} table="categories" what={t('categorías en {currency}', { currency: block.currency })}
                     scope={period} currency={block.currency} query={compare} />
        </>
      )} />
    </section>
  )
}
