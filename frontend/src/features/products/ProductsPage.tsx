/**
 * Pantalla «Productos» (InsightFlow.md §7.2, D34 y D35), con el filtro por país
 * y región de §7.3. En la lista se eligen de 2 a 5 productos para compararlos (D54); con
 * `?ver=categorias`, la pantalla va por categorías (D55); con `?ver=modelos`, por modelos (D124).
 *
 * Por moneda (D24): lo que suman los productos y lo que la lista no incluye
 * (descuentos y ventas sin código), la evolución del producto elegido y la lista,
 * por ventas netas o por unidades. El lugar va en la dirección (`?pais=&region=`), para
 * llegar desde «Países». Todas las cifras llegan de la API.
 */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import type { AbcGroup, Company, CurrencyProducts, ProductOrder, ProductSales } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { SegmentedField } from '../../components/SegmentedField'
import { formatAmount, formatDateRange, formatInteger, formatQuantity } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { CompareField, ComparedCells, ComparedHeaders, ComparedLine, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { useRowComparison } from '../compare/useRowComparison'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { ShareCell } from '../geography/ShareCell'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { MarginCells, MarginHeaders, MarginLine } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, type Granularity, periodFromAddress } from '../panel/period'
import { usePeriod } from '../panel/usePeriod'
import { CategoriesView } from './CategoriesView'
import { CompareCell, CompareStatus } from './CompareControls'
import { ModelsView } from './ModelsView'
import { ProductGroups } from './ProductGroups'
import { ProductsIndex } from './ProductsIndex'
import { StoppingSection } from './StoppingSection'
import { TogetherCard } from './TogetherCard'
import { ProductStockCard } from '../stock/ProductStockCard'
import { MergedCodes } from '../merges/MergedCodes'
import { useCompared, type Compared } from './useCompared'
import '../panel/Panel.css'
import '../customers/Customers.css'
import '../geography/Analysis.css'
import './Products.css'
import { t, options, tn } from '../../i18n'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

const ComparisonChart = lazy(() => import('./ComparisonChart').then((m) => ({ default: m.ComparisonChart })))

const PAGE_SIZE = 50

const VIEWS = options([{ id: 'productos' as const, label: 'Productos' }, { id: 'categorias' as const, label: 'Categorías' },
                       { id: 'modelos' as const, label: 'Modelos' }], 'label')

const GROUPS = options([{ id: 'all' as const, label: 'Todos' }, { id: 'a' as const, label: 'A' },
                        { id: 'b' as const, label: 'B' }, { id: 'c' as const, label: 'C' }], 'label')

const ORDERS = options<SortOption<ProductOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'units', label: 'Unidades', noun: 'unidades', type: 'number' },
  { id: 'name', label: 'Producto', noun: 'nombre', type: 'text' },
], 'label', 'noun')

export function ProductsPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>{t('Productos')}</h1>
        <p className="muted">{t('Ventas confirmadas de {name} por producto, por categoría o por modelo.', { name: company.name })}</p>
      </header>
      {coverage.isPending && <p className="muted">{t('Cargando…')}</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <ProductsBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        : <NoSales company={company} />)}
    </>
  )
}

function ProductsBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const [params, setParams] = useSearchParams()
  const [place, setPlace] = usePlace()
  const view = VIEWS.find(({ id }) => id === params.get('ver'))?.id ?? 'productos'
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  // Un producto que llega del buscador se abre con toda su historia: puede llevar meses sin venderse.
  const found = params.get('producto')
  const periodState = usePeriod({ first, last }, periodFromAddress(params) ?? (found ? 'all' : 'last12m'),
                                () => setChosenGranularity(null))
  const period: Scope = { ...periodState.period, ...place }
  const granularity = chosenGranularity ?? autoGranularity(period)

  function setParam(name: string, value: string | undefined) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      if (value) next.set(name, value)
      else next.delete(name)
      return next
    })
  }

  return (
    <div className="stack panel">
      <FilterBar state={periodState} saved={<SavedViews company={company} screen="products" period={periodState} />} view={(
        <SegmentedField label={t('Ver por')} options={VIEWS} value={view}
                        onChange={(id) => setParam('ver', id === 'productos' ? undefined : id)} />
      )}>
        <PlaceFilter company={company} period={period} value={place} onChange={setPlace} />
        <CompareField period={periodState.period} />
      </FilterBar>
      {view === 'modelos' && <ModelsView company={company} period={period} />}
      {view === 'categorias' && (
        <CategoriesView company={company} period={period} granularity={granularity}
                        onGranularity={setChosenGranularity} />
      )}
      {view === 'productos' && (
        <ProductsView key={found ?? ''} company={company} period={period}
                        granularity={granularity} onGranularity={setChosenGranularity} />
      )}
    </div>
  )
}

function ProductsView({ company, period, granularity, onGranularity }: {
  company: Company, period: Scope,
  granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const { query: compare } = useRowComparison()
  const summary = useQuery({
    queryKey: ['product-summary', company.id, period, compare],
    queryFn: () => api.getProductSummary(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const blocks = summary.data?.by_currency ?? []

  return (
    <>
      <ErrorMessage error={summary.error} />
      {summary.data && (
        <div className="stack" aria-busy={summary.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(summary.data.date_from, summary.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={period} />
          </p>
          <ComparisonNote comparison={summary.data.comparison} />
          {blocks.length === 0 && <div className="notice">{noSalesMessage(period)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} block={block}
                           granularity={granularity}
                           onGranularity={onGranularity} />
          ))}
          <Definitions definitions={summary.data.definitions} />
        </div>
      )}
    </>
  )
}

function CurrencyBlock({ company, period, block, granularity, onGranularity }: {
  company: Company, period: Scope, block: CurrencyProducts,
  granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  // Sin ningún coste en la empresa no hay columnas ni orden por margen (D79).
  const withMargin = Boolean(block.margin)
  // Sin poder comparar (faltan datos de entonces) tampoco hay columnas (D120).
  const withCompared = Boolean(block.compared)
  const { query: compare } = useRowComparison()
  const sort = useSort<ProductOrder>('orden', [...ORDERS, ...(withMargin ? [MARGIN_SORT] : []),
                                               ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const { order, direction } = sort
  const [params] = useSearchParams()
  // El elegido en el buscador (D87), solo en el bloque de su moneda.
  const found = params.get('moneda') === block.currency ? params.get('producto') : null
  const [chosen, setChosen] = useState<string | null>(found)
  const compared = useCompared()
  const [group, setGroup] = useState<AbcGroup | 'all'>('all')
  const comparing = compared.items.length >= 2
  const products = useInfiniteQuery({
    queryKey: ['products', company.id, block.currency, period, order, direction, group, compare],
    queryFn: ({ pageParam }) => api.listProducts(company.id, period, block.currency, {
      order, direction, cursor: pageParam, limit: PAGE_SIZE, group: group === 'all' ? undefined : group, ...compare,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = products.data?.pages.flatMap((page) => page.items) ?? []
  // Puede no estar en las páginas pedidas de la lista: se enseña igual su evolución.
  const selected: Pick<ProductSales, 'product_ref' | 'product_name'> | undefined =
    items.find((p) => p.product_ref === chosen)
    ?? (chosen !== null && chosen === found ? { product_ref: found, product_name: params.get('nombre') } : items[0])
  const evolution = useQuery({
    queryKey: ['product-evolution', company.id, block.currency, selected?.product_ref, period, granularity],
    queryFn: () => api.getProductEvolution(company.id, period, block.currency, selected!.product_ref,
                                           granularity),
    enabled: selected !== undefined && !comparing,
    placeholderData: keepPreviousData,
  })
  // Mientras llega la del producto elegido, `data` es la del anterior: no puede ir bajo su nombre.
  // Con el código de uno unido a otro (D118), en un enlace guardado, llega la del principal.
  const shown = evolution.data?.product_ref === selected?.product_ref || !evolution.isPlaceholderData
    ? evolution.data : undefined
  const headingId = `products-${block.currency}`

  return (
    <section aria-labelledby={headingId} className="currency-block products-block">
      <h2 id={headingId}>{t('Productos en {currency}', { currency: block.currency })}</h2>
      <p className="muted small">
        {tn('{n} producto con {amount} de ventas netas.', '{n} productos con {amount} de ventas netas.',
            { n: block.products, amount: formatAmount(block.net_sales, block.currency) })}{' '}
        {block.lines_without_product > 0
          ? tn('No incluyen los descuentos ({discounts}), que no son de ningún producto, ni {n} línea sin código de producto ({amount}).',
               'No incluyen los descuentos ({discounts}), que no son de ningún producto, ni {n} líneas sin código de producto ({amount}).',
               { n: block.lines_without_product, discounts: formatAmount(block.discounts, block.currency),
                 amount: formatAmount(block.net_sales_without_product, block.currency) })
          : t('No incluyen los descuentos ({discounts}), que no son de ningún producto.',
              { discounts: formatAmount(block.discounts, block.currency) })}
      </p>
      <ComparedLine compared={block.compared} currency={block.currency} />
      <MarginLine margin={block.margin} currency={block.currency} />
      <ProductsIndex currency={block.currency} />
      <ProductGroups company={company} period={period} currency={block.currency} />
      <div id={`evolution-${block.currency}`} className="stack-sm product-section">
        {comparing && (
          <ProductComparison company={company} period={period} currency={block.currency}
                             compared={compared} granularity={granularity} onGranularity={onGranularity} />
        )}
        {selected && !comparing && (
          <Suspense fallback={<div className="card chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
            <EvolutionChart
              currency={block.currency} title={t('Evolución de las ventas netas: {name}', { name: label(selected) })}
              series={shown} period={period} granularity={shown?.granularity as Granularity ?? granularity}
              chosenGranularity={granularity} onGranularity={onGranularity}
              definition={undefined} loading={evolution.isFetching} error={evolution.error} />
          </Suspense>
        )}
        {selected && !comparing && <MergedCodes company={company} kind="product" code={selected.product_ref} />}
      </div>
      {selected && !comparing && (
        <div id={`together-card-${block.currency}`} className="product-section">
          <TogetherCard company={company} period={period} currency={block.currency}
                        product={selected.product_ref} name={label(selected)} />
        </div>
      )}
      {selected && !comparing && (
        <ProductStockCard company={company} product={selected.product_ref} name={label(selected)} />
      )}
      <div id={`product-list-${block.currency}`} className="product-section">
        <SegmentedField label={t('Grupo')} options={GROUPS} value={group} onChange={setGroup} />
        {group !== 'all' && <p className="muted small">{t('El archivo que se descarga lleva todos los productos.')}</p>}
      </div>
      <ErrorMessage error={products.error} />
      <CompareStatus compared={compared} one="product" />
      {items.length > 0 && (
        <ExportButtons company={company} table="products" what={t('productos en {currency}', { currency: block.currency })}
                       scope={period} currency={block.currency} query={{ order: order === 'name' ? undefined : order, ...compare }} />
      )}
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('productos en {currency}', { currency: block.currency })} />
        <table className={withMargin || withCompared ? 'table table-records records-wide' : 'table table-records'}
               aria-busy={products.isFetching}>
          <caption>{t('Productos en {currency}, {order}', { currency: block.currency, order: sort.caption })}</caption>
          <thead>
            <tr>
              <th scope="col">{t('Comparar')}</th>
              <th scope="col" className="num">#</th>
              <SortHeader sort={sort} id="name">{t('Producto')}</SortHeader>
              <SortHeader sort={sort} id="units" className="num">{t('Unidades')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
              {withCompared && <ComparedHeaders sort={sort} />}
              {withMargin && <MarginHeaders sort={sort} />}
            </tr>
          </thead>
          <tbody>
            {items.map((p, i) => (
              <ProductRow key={p.product_ref} position={i + 1} product={p} currency={block.currency}
                          compared={compared} withMargin={withMargin} withCompared={withCompared} selected={!comparing && p.product_ref === selected?.product_ref}
                          onSelect={(ref) => { setChosen(ref); compared.clear() }} />
            ))}
            {products.isSuccess && items.length === 0 && (
              <tr><td colSpan={5 + (withMargin ? 3 : 0) + (withCompared ? 2 : 0)} className="muted">{t('No hay productos que mostrar.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {products.isPending && <p className="muted">{t('Cargando productos…')}</p>}
      {products.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={products.isFetchingNextPage}
                  onClick={() => void products.fetchNextPage()}>
            {t('Ver más productos')}
          </button>
        </div>
      )}
      <StoppingSection company={company} period={period} currency={block.currency} />
    </section>
  )
}

/** Los productos elegidos en un mismo gráfico, y sus totales del periodo (D54). */
function ProductComparison({ company, period, currency, compared, granularity, onGranularity }: {
  company: Company, period: Scope, currency: string, compared: Compared,
  granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const refs = compared.items.map((item) => item.key)
  const comparison = useQuery({
    queryKey: ['product-comparison', company.id, currency, refs, period, granularity],
    queryFn: () => api.compareProducts(company.id, period, currency, refs, granularity),
    placeholderData: keepPreviousData,
  })
  const slots = new Map(compared.items.map((item) => [item.key, item.slot]))
  // Mientras llega la comparación nueva se ve la anterior, sin los que se han quitado.
  const products = (comparison.data?.products ?? []).filter((p) => slots.has(p.product_ref))

  return (
    <>
      <Suspense fallback={<div className="card chart-placeholder muted">{t('Cargando el gráfico…')}</div>}>
        <ComparisonChart
          currency={currency} title={t('Comparación de las ventas netas')}
          series={products.map((p) => ({ key: p.product_ref, slot: slots.get(p.product_ref)!, label: label(p),
                                         points: p.points }))}
          period={period} granularity={comparison.data?.granularity as Granularity ?? granularity}
          chosenGranularity={granularity} onGranularity={onGranularity}
          loading={comparison.isFetching} error={comparison.error} />
      </Suspense>
      {products.length > 0 && (
        <div className="table-wrap">
          <table className="table table-records" aria-busy={comparison.isFetching}>
            <caption>{t('Productos comparados en {currency}', { currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Producto')}</th>
                <th scope="col" className="num">{t('Unidades')}</th>
                <th scope="col" className="num">{t('Ventas netas')}</th>
                <th scope="col">{t('Peso en los productos')}</th>
                <th scope="col"><span className="visually-hidden">{t('Acciones')}</span></th>
              </tr>
            </thead>
            <tbody>
              {products.map((p) => (
                <tr key={p.product_ref}>
                  <td className="product-name cell-title">
                    <span className="series-name">
                      <span className={`swatch series-${slots.get(p.product_ref)}`} aria-hidden="true" />
                      {label(p)}
                    </span>
                    <small>{p.product_ref}</small>
                  </td>
                  <td className="num" data-label={t('Unidades')}>{p.units === null ? '—' : formatQuantity(p.units)}</td>
                  <td className="num cell-main" data-unit={currency}>{formatAmount(p.net_sales)}</td>
                  <td data-label={t('Peso')}><ShareCell share={p.share_pct} /></td>
                  <td className="cell-action">
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => compared.toggle(p.product_ref)}
                            aria-label={t('Quitar {name} de la comparación', { name: label(p) })}>
                      {t('Quitar')}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}

function ProductRow({ position, product, currency, compared, withMargin, withCompared, selected, onSelect }: {
  position: number, product: ProductSales, currency: string, compared: Compared, withMargin: boolean, withCompared: boolean,
  selected: boolean,
  onSelect: (ref: string) => void,
}) {
  return (
    <tr className={selected ? 'row-selected' : undefined}>
      <CompareCell compared={compared} id={product.product_ref} label={label(product)} />
      <td className="num muted" data-label={t('N.º')}>{formatInteger(position)}</td>
      <td className="product-name cell-title">
        <button type="button" className="link-button" aria-pressed={selected}
                aria-label={t('Ver la evolución de {name}', { name: label(product) })} onClick={() => onSelect(product.product_ref)}>
          {label(product)}
        </button>
        <small>
          {product.product_ref}
          {product.abc_group && ` · ${t('Grupo {group}', { group: product.abc_group.toUpperCase() })}`}
          {product.names > 1 && ` · ${tn('{n} descripciones', '{n} descripciones', { n: product.names })}`}
        </small>
      </td>
      <td className="num" data-label={t('Unidades')}>{product.units === null ? '—' : formatQuantity(product.units)}</td>
      <td className="num cell-main" data-unit={currency}>{formatAmount(product.net_sales)}</td>
      {withCompared && <ComparedCells compared={product.compared} />}
      {withMargin && <MarginCells margin={product.margin} currency={currency} />}
    </tr>
  )
}

function label(product: { product_ref: string, product_name: string | null }): string {
  return product.product_name ?? product.product_ref
}
