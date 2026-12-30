/** La lista de productos de cada moneda y, al lado, el elegido o los que se comparan (D34, D54, D132). */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { useApi } from '../../api/context'
import type { CompareQuery } from '../../api/client'
import type { AbcGroup, Company, CurrencyProducts, ProductOrder, ProductSales } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { Loading } from '../../components/Loading'
import { SegmentedField } from '../../components/SegmentedField'
import { SortHeader, SortSelect } from '../../components/sortable'
import { useSort, type SortOption } from '../../components/useSort'
import { useScreen } from '../../components/useScreen'
import { currencySign, formatAmount, formatInteger, formatQuantity } from '../../format'
import { ComparedCells, ComparedHeaders } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { ShareCell } from '../geography/ShareCell'
import { largest } from '../geography/shares'
import type { Scope } from '../geography/usePlace'
import { MarginCells, MarginHeaders } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'
import type { Granularity } from '../panel/period'
import { CompareCell, CompareStatus } from './CompareControls'
import { usePicked } from './picked'
import { ListAndDetail, PickLink } from './PickedLayout'
import { ProductGroups } from './ProductGroups'
import { ProductPanel } from './ProductPanel'
import { StoppingSection } from './StoppingSection'
import { useCompared, type Compared } from './useCompared'
import { ListTotal, ViewBody } from './ViewBody'
import { t, options, tn } from '../../i18n'

const ComparisonChart = lazy(() => import('./ComparisonChart').then((m) => ({ default: m.ComparisonChart })))

const PAGE_SIZE = 25

const GROUPS = options([{ id: 'all' as const, label: 'Todos' }, { id: 'a' as const, label: 'Altas (A)' },
                        { id: 'b' as const, label: 'Medias (B)' }, { id: 'c' as const, label: 'Bajas (C)' }], 'label')

const ORDERS = options<SortOption<ProductOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'units', label: 'Unidades', noun: 'unidades', type: 'number' },
  { id: 'name', label: 'Producto', noun: 'nombre', type: 'text' },
], 'label', 'noun')

type Props = {
  company: Company, period: Scope, compare: CompareQuery,
  granularity: Granularity, onGranularity: (g: Granularity) => void,
}

/** Con `stopping`, los que se están parando (D83) en lugar de la lista. */
export function ProductsView({ stopping = false, ...props }: Props & { stopping?: boolean }) {
  const { company, period, compare } = props
  const api = useApi()
  const summary = useQuery({
    queryKey: ['product-summary', company.id, period, compare],
    queryFn: () => api.getProductSummary(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  // En los parados el periodo no cuenta: ni sus fechas ni con qué se compara dicen nada.
  if (stopping) {
    return (
      <>
        <ErrorMessage error={summary.error} />
        {summary.isPending && <Loading shape="rows" text={t('Cargando productos…')} />}
        <Stopping {...props} currencies={summary.data?.by_currency.map((block) => block.currency) ?? []} />
      </>
    )
  }
  return (
    <>
      <ErrorMessage error={summary.error} />
      {summary.isPending && <Loading shape="rows" text={t('Cargando productos…')} />}
      {summary.data && (
        <ViewBody company={company} period={period} data={summary.data} busy={summary.isFetching}>
          {(block, single) => <CurrencyBlock key={block.currency} {...props} block={block} single={single} />}
        </ViewBody>
      )}
    </>
  )
}

function Stopping({ currencies, ...props }: Props & { currencies: string[] }) {
  const { of } = usePicked()
  // Uno parado puede no tener ventas en el periodo, y con él ninguna moneda: su enlace la dice.
  return currencies.map((currency) => {
    const picked = of('producto', currency)
    return (
      <ListAndDetail key={currency}
                     list={<StoppingSection company={props.company} period={props.period} currency={currency} />}
                     detail={picked && <ProductPanel {...props} currency={currency} code={picked.key} name={picked.name} />} />
    )
  })
}

function CurrencyBlock({ block, single, ...props }: Props & { block: CurrencyProducts, single: boolean }) {
  const { company, period, compare, granularity, onGranularity } = props
  const api = useApi()
  const { of, to } = usePicked()
  // Sin ningún coste en la empresa no hay columnas ni orden por margen (D79).
  const withMargin = Boolean(block.margin)
  // Sin poder comparar (faltan datos de entonces) tampoco hay columnas (D120).
  const withCompared = Boolean(block.compared)
  const sort = useSort<ProductOrder>('orden', [...ORDERS, ...(withMargin ? [MARGIN_SORT] : []),
                                               ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const { order, direction } = sort
  const compared = useCompared()
  const comparing = compared.items.length >= 2
  const [group, setGroup] = useState<AbcGroup | 'all'>('all')
  const products = useInfiniteQuery({
    queryKey: ['products', company.id, block.currency, period, order, direction, group, compare],
    queryFn: ({ pageParam }) => api.listProducts(company.id, period, block.currency, {
      order, direction, cursor: pageParam, limit: PAGE_SIZE, group: group === 'all' ? undefined : group, ...compare,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    // Al cambiar de orden o de grupo, la lista de antes sigue hasta que llega la nueva.
    placeholderData: keepPreviousData,
  })
  const items = products.data?.pages.flatMap((page) => page.items) ?? []
  const picked = of('producto', block.currency)
  // Puede no estar en las páginas pedidas de la lista: se enseña igual.
  const row = items.find((p) => p.product_ref === picked?.key)
  // Sin sitio al lado, no hay ninguno elegido hasta que se entra en él.
  const beside = useScreen() === 'desktop'
  const selected = picked ? { code: picked.key, name: row?.product_name ?? picked.name, group: row?.abc_group }
    : beside && items[0] ? { code: items[0].product_ref, name: items[0].product_name, group: items[0].abc_group } : undefined
  const headingId = `products-${block.currency}`

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId} className={single ? 'visually-hidden' : undefined}>{t('Productos en {currency}', { currency: block.currency })}</h2>
      <ListTotal net={block.net_sales} currency={block.currency} compared={block.compared} margin={block.margin}
                 of={tn('de ventas netas en {n} producto.', 'de ventas netas en {n} productos.', { n: block.products })}
                 without={block.lines_without_product > 0
                   ? tn('No incluyen los descuentos ({discounts}), que no son de ningún producto, ni {n} línea sin código de producto ({amount}).',
                        'No incluyen los descuentos ({discounts}), que no son de ningún producto, ni {n} líneas sin código de producto ({amount}).',
                        { n: block.lines_without_product, discounts: formatAmount(block.discounts, block.currency),
                          amount: formatAmount(block.net_sales_without_product, block.currency) })
                   : t('No incluyen los descuentos ({discounts}), que no son de ningún producto.',
                       { discounts: formatAmount(block.discounts, block.currency) })} />
      <ListAndDetail
        compared={comparing && (
          <div className="picked">
            <ProductComparison company={company} period={period} currency={block.currency}
                               compared={compared} granularity={granularity} onGranularity={onGranularity} />
          </div>
        )}
        detail={selected && <ProductPanel {...props} currency={block.currency} {...selected} />}
        list={(
          <>
            <SegmentedField label={t('Por ventas')} options={GROUPS} value={group} onChange={setGroup} />
            {group !== 'all' && <p className="muted small">{t('El archivo que se descarga lleva todos los productos.')}</p>}
            <ErrorMessage error={products.error} />
            <CompareStatus compared={compared} one="product" />
            {!products.isPending && <div className="table-wrap">
              <SortSelect sort={sort} what={t('productos en {currency}', { currency: block.currency })} />
              <table className={`table table-records only-main ${withMargin || withCompared ? 'records-wide' : ''}`} data-order={sort.order}
                     aria-busy={products.isFetching}>
                <caption>{t('Productos en {currency}, {order}', { currency: block.currency, order: sort.caption })}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('Comparar')}</th>
                    <th scope="col" className="num cell-extra">#</th>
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
                                compared={compared} withMargin={withMargin} withCompared={withCompared}
                                selected={!comparing && p.product_ref === selected?.code}
                                to={to('producto', p.product_ref, p.product_name, block.currency)} />
                  ))}
                  {products.isSuccess && items.length === 0 && (
                    <tr><td colSpan={5 + (withMargin ? 3 : 0) + (withCompared ? 2 : 0)} className="muted">{t('No hay productos que mostrar.')}</td></tr>
                  )}
                </tbody>
              </table>
            </div>}
            {products.isPending && <Loading shape="rows" text={t('Cargando productos…')} />}
            {products.hasNextPage && (
              <div>
                <button type="button" className="btn btn-secondary" disabled={products.isFetchingNextPage}
                        onClick={() => void products.fetchNextPage()}>
                  {t('Ver más productos')}
                </button>
              </div>
            )}
            {items.length > 0 && (
              <ExportButtons company={company} table="products" what={t('productos en {currency}', { currency: block.currency })}
                             scope={period} currency={block.currency} query={{ order: order === 'name' ? undefined : order, ...compare }} />
            )}
          </>
        )} />
      {!products.isPending && <ProductGroups company={company} period={period} currency={block.currency} />}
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
      <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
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
          <table className="table table-records only-main" aria-busy={comparison.isFetching}>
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
                  <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(p.net_sales)}</td>
                  <td data-label={t('Peso')}><ShareCell share={p.share_pct} most={largest(products)} /></td>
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

function ProductRow({ position, product, currency, compared, withMargin, withCompared, selected, to }: {
  position: number, product: ProductSales, currency: string, compared: Compared, withMargin: boolean, withCompared: boolean,
  selected: boolean, to: string,
}) {
  return (
    <tr className={selected ? 'row-selected' : undefined}>
      <CompareCell compared={compared} id={product.product_ref} label={label(product)} />
      <td className="num muted cell-extra" data-label={t('N.º')}>{formatInteger(position)}</td>
      <td className="product-name cell-title">
        <PickLink to={to} current={selected} onPick={compared.clear}>{label(product)}</PickLink>
        <small>
          {product.product_ref}
          {product.abc_group && ` · ${t('Grupo {group}', { group: product.abc_group.toUpperCase() })}`}
          {product.names > 1 && ` · ${tn('{n} descripciones', '{n} descripciones', { n: product.names })}`}
        </small>
      </td>
      <td className="num" data-label={t('Unidades')}>{product.units === null ? '—' : formatQuantity(product.units)}</td>
      <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(product.net_sales)}</td>
      {withCompared && <ComparedCells compared={product.compared} />}
      {withMargin && <MarginCells margin={product.margin} currency={currency} />}
    </tr>
  )
}

function label(product: { product_ref: string, product_name: string | null }): string {
  return product.product_name ?? product.product_ref
}
