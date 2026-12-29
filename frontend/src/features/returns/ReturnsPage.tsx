/**
 * Pantalla «Devoluciones» (IMPROVEMENTS.md, mejora 11; D78): cuánto se devuelve, se anula y se
 * descuenta, por periodo y por producto o, con `?ver=categorias`, por categoría; con
 * `?ver=promociones`, por cupón o promoción (D123).
 *
 * Por moneda (D24). Las devoluciones y las anulaciones van siempre por separado. Todas las
 * cifras, también la tasa, llegan de la API.
 */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useId, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import { Loading } from '../../components/Loading'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type Sort, type SortOption } from '../../components/useSort'
import type { Company, CurrencyReturns, ReturnFigures, ReturnOrder } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { formatAmount, formatDateRange, formatMoney, formatPercent } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { AnalysisPage } from '../panel/AnalysisPage'
import { FilterBar } from '../panel/FilterBar'
import { SavedViews } from '../saved/SavedViews'
import { GRANULARITIES, type Granularity } from '../panel/period'
import { useGranularity, usePeriod } from '../panel/usePeriod'
import { useScreenLink } from '../filters/kept'
import { Promotions } from './Promotions'
import '../panel/Panel.css'
import '../customers/Customers.css'
import '../geography/Analysis.css'
import './Returns.css'
import { t, options, tn, tx } from '../../i18n'

const ReturnsChart = lazy(() => import('./ReturnsChart').then((m) => ({ default: m.ReturnsChart })))

const PAGE_SIZE = 25

const VIEWS = options([{ id: 'productos' as const, label: 'Productos' }, { id: 'categorias' as const, label: 'Categorías' },
                       { id: 'promociones' as const, label: 'Promociones' }], 'label')
type View = (typeof VIEWS)[number]['id']

const ORDERS = options<SortOption<ReturnOrder>, 'label' | 'noun'>([
  { id: 'amount', label: 'Devuelto y anulado', noun: 'importe devuelto y anulado', type: 'number' },
  { id: 'rate', label: 'Tasa', noun: 'tasa de devolución', type: 'number' },
  { id: 'price_discounts', label: 'Descuento en el precio', noun: 'descuento en el precio', type: 'number' },
  { id: 'name', label: 'Nombre', noun: 'nombre', type: 'text' },
  { id: 'sales', label: 'Vendido', noun: 'vendido', type: 'number' },
  { id: 'returned', label: 'Devoluciones', noun: 'devoluciones', type: 'number' },
  { id: 'cancelled', label: 'Anulaciones', noun: 'anulaciones', type: 'number' },
], 'label', 'noun')

export function ReturnsPage({ company }: { company: Company }) {
  return (
    <AnalysisPage company={company} title={t('Devoluciones')}
                  description={t('Cuánto se devuelve, se anula y se descuenta de las ventas confirmadas de {name}.', { name: company.name })}>
      {(coverage) => <ReturnsBody company={company} {...coverage} />}
    </AnalysisPage>
  )
}

function ReturnsBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const [place, setPlace] = usePlace()
  const view = VIEWS.find(({ id }) => id === params.get('ver'))?.id ?? 'productos'
  const periodState = usePeriod({ first, last })
  const [granularity, chooseGranularity] = useGranularity(periodState.period)
  const period: Scope = { ...periodState.period, ...place }
  const summary = useQuery({
    queryKey: ['returns', company.id, period],
    queryFn: () => api.getReturns(company.id, period),
    placeholderData: keepPreviousData,
  })
  const blocks = summary.data?.by_currency ?? []

  function show(id: View) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      if (id !== 'productos') next.set('ver', id)
      else next.delete('ver')
      return next
    })
  }

  return (
    <div className="stack panel">
      <FilterBar company={company} state={periodState} place={[place, setPlace]}
                 saved={<SavedViews company={company} screen="returns" period={periodState} />} view={(
        <SegmentedField label={t('Ver por')} options={VIEWS} value={view} onChange={show} />
      )} />
      <ErrorMessage error={summary.error} />
      {summary.isPending && <Loading shape="page" />}
      {summary.data && (
        <div className="stack customers" aria-busy={summary.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(summary.data.date_from, summary.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={place} />
          </p>
          {blocks.length === 0 && <div className="notice">{noSalesMessage(place)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} block={block} alone={blocks.length === 1}
                           view={view}
                           granularity={granularity}
                           onGranularity={chooseGranularity} />
          ))}
          <Definitions definitions={summary.data.definitions} />
        </div>
      )}
    </div>
  )
}

type BlockProps = { company: Company, period: Scope, block: CurrencyReturns }

function CurrencyBlock({ company, period, block, alone, view, granularity, onGranularity }: BlockProps & {
  /** Con una sola moneda, su nombre sobra a la vista. */
  alone: boolean,
  view: View, granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const { currency } = block
  const id = `returns-${currency}`
  return (
    <section aria-labelledby={id} className="currency-block">
      <h2 id={id} className={alone ? 'visually-hidden' : undefined}>{t('Devoluciones en {currency}', { currency })}</h2>
      {block.rate_pct !== null && (
        <p className="returns-answer">
          {tx('Vuelve el <b>{percent}</b> de lo vendido: {undone} de {sales}.', {
            percent: formatPercent(block.rate_pct), undone: formatMoney(block.undone, currency),
            sales: formatMoney(block.sales, currency), b: (text) => <strong>{text}</strong>,
          })}
        </p>
      )}
      <div className="kpi-grid">
        <Tile name={t('Tasa de devolución')}>
          {block.rate_pct === null
            ? (
              <>
                <p className="kpi-value kpi-value-missing">{t('No disponible')}</p>
                <p className="kpi-reason">{t('Hacen falta al menos 10 ventas en el periodo.')}</p>
              </>
            )
            : (
              <>
                <p className="kpi-value"><span className="kpi-number">{formatPercent(block.rate_pct)}</span></p>
                <p className="kpi-reason">{t('Devuelto y anulado, entre lo vendido.')}</p>
              </>
            )}
        </Tile>
        <AmountTile name={t('Devoluciones')} amount={block.returned} currency={currency} />
        <AmountTile name={t('Anulaciones')} amount={block.cancelled} currency={currency} />
        <AmountTile name={t('Descuentos')} amount={block.discounts} currency={currency} />
      </div>
      <p className="muted small">
        {t('Se vendió por {sales}. Restando las devoluciones, las anulaciones y los descuentos quedan {net} de ventas netas.',
           { sales: formatAmount(block.sales, currency), net: formatAmount(block.net_sales, currency) })}
        {block.price_discounts !== null && (
          <>{' '}{t('Aparte, las ventas ya llevan restados {amount} de descuentos en el precio, tal como vienen en el archivo: con impuestos, si sus precios los incluyen.',
                    { amount: formatAmount(block.price_discounts, currency) })}</>
        )}
      </p>
      <Evolution company={company} period={period} block={block} granularity={granularity}
                 onGranularity={onGranularity} />
      {view === 'productos' && <Products company={company} period={period} block={block} />}
      {view === 'categorias' && <Categories company={company} period={period} block={block} />}
      {view === 'promociones' && <Promotions company={company} period={period} currency={currency} />}
    </section>
  )
}

function Tile({ name, children }: { name: string, children: ReactNode }) {
  const id = useId()
  return (
    <div role="group" aria-labelledby={id} className="kpi">
      <span id={id} className="kpi-label">{name}</span>
      {children}
    </div>
  )
}

function AmountTile({ name, amount, currency }: { name: string, amount: string, currency: string }) {
  return (
    <Tile name={name}>
      <p className="kpi-value">
        <span className="kpi-number">{formatAmount(amount)}</span>
        <span className="kpi-unit"> {currency}</span>
      </p>
    </Tile>
  )
}

function Evolution({ company, period, block, granularity, onGranularity }: BlockProps & {
  granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const id = useId()
  const evolution = useQuery({
    queryKey: ['returns-evolution', company.id, block.currency, period, granularity],
    queryFn: () => api.getReturnsEvolution(company.id, period, block.currency, granularity),
    placeholderData: keepPreviousData,
  })
  return (
    <section aria-labelledby={id} className="card chart-card" aria-busy={evolution.isFetching}>
      <div className="chart-head">
        <div>
          <h3 id={id}>{t('Evolución de lo devuelto y anulado')}</h3>
          <p className="muted small">{t('Cada devolución y anulación, en el día en que se hizo.')}</p>
        </div>
        <div className="segmented" role="group" aria-label={t('Agrupar por')}>
          {GRANULARITIES.map(({ id: g, label }) => (
            <button key={g} type="button" className="segmented-item" aria-pressed={granularity === g}
                    onClick={() => onGranularity(g)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <ErrorMessage error={evolution.error} />
      {evolution.data && (
        <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
          <ReturnsChart evolution={evolution.data} period={period}
                        granularity={evolution.data.granularity as Granularity} />
        </Suspense>
      )}
    </section>
  )
}

function Products({ company, period, block }: BlockProps) {
  const api = useApi()
  const { currency } = block
  const priced = block.price_discounts !== null
  // Al cambiar de periodo puede dejar de haber descuentos en el precio.
  const sort = useSort('orden', ORDERS.filter(({ id }) => priced || id !== 'price_discounts'), 'amount')
  const { order, direction } = sort
  const link = useScreenLink(company)
  const products = useInfiniteQuery({
    queryKey: ['returned-products', company.id, currency, period, order, direction],
    queryFn: ({ pageParam }) => api.listReturnedProducts(company.id, period, currency, {
      order, direction, cursor: pageParam, limit: PAGE_SIZE,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = products.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <>
      <ErrorMessage error={products.error} />
      {products.isPending && <Loading shape="rows" text={t('Cargando productos…')} />}
      {products.isSuccess && items.length === 0 && (
        <div className="notice">{t('Ningún producto tiene devoluciones, anulaciones ni descuentos en el precio.')}</div>
      )}
      {items.length > 0 && (
        <FiguresTable
          caption={priced
            ? t('Productos con devoluciones o descuentos en {currency}, {order}', { currency, order: sort.caption })
            : t('Productos con devoluciones en {currency}, {order}', { currency, order: sort.caption })}
          view="products" priced={priced} busy={products.isFetching} sort={sort}
          rows={items.map((p) => ({ key: p.product_ref, name: p.product_name ?? p.product_ref,
                                    ref: p.product_ref, figures: p,
                                    to: link('/productos', { ver: 'productos', producto: p.product_ref, moneda: currency,
                                                             ...(p.product_name ? { nombre: p.product_name } : {}) }) }))} />
      )}
      {products.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={products.isFetchingNextPage}
                  onClick={() => void products.fetchNextPage()}>
            {t('Ver más productos')}
          </button>
        </div>
      )}
      {Number(block.undone_without_product) !== 0 && (
        <p className="muted small">
          {t('No están en la lista {amount} devueltos o anulados en líneas sin código de producto.',
             { amount: formatAmount(block.undone_without_product, currency) })}
        </p>
      )}
    </>
  )
}

function Categories({ company, period, block }: BlockProps) {
  const api = useApi()
  const { currency } = block
  const categories = useQuery({
    queryKey: ['returned-categories', company.id, currency, period],
    queryFn: () => api.listReturnedCategories(company.id, period, currency),
    placeholderData: keepPreviousData,
  })
  const sort = useSort('orden_categorias', ORDERS.filter(({ id }) => block.price_discounts !== null || id !== 'price_discounts'), 'amount')
  const items = sortRows(categories.data?.categories ?? [], sort, {
    name: (c) => c.category, sales: (c) => c.sales, returned: (c) => c.returned, cancelled: (c) => c.cancelled,
    amount: (c) => c.undone, rate: (c) => c.rate_pct, price_discounts: (c) => c.price_discounts,
  })
  const anyCategory = items.some((c) => c.category !== null)

  return (
    <>
      <ErrorMessage error={categories.error} />
      {categories.isPending && <Loading shape="rows" text={t('Cargando categorías…')} />}
      {categories.data && !anyCategory && (
        <div className="notice">
          {t('Las ventas de este periodo no traen categoría. Si el archivo de origen la tiene, indica su columna en el perfil al importar.')}
        </div>
      )}
      {anyCategory && (
        <FiguresTable
          caption={t('Categorías en {currency}, {order}', { currency, order: sort.caption })} view="categories" sort={sort}
          priced={block.price_discounts !== null} busy={categories.isFetching}
          rows={items.map((c) => ({ key: c.key, name: c.category ?? t('Sin categoría'), figures: c }))} />
      )}
    </>
  )
}

type Row = { key: string, name: string, ref?: string, to?: string, figures: ReturnFigures }

function FiguresTable({ caption, view, rows, priced, busy, sort }: {
  caption: string, view: 'products' | 'categories', rows: Row[], priced: boolean, busy: boolean, sort: Sort<ReturnOrder>,
}) {
  return (
    <>
      <div className="table-wrap">
        <SortSelect sort={sort} what={view === 'products' ? t('productos devueltos') : t('categorías devueltas')} />
        <table className="table table-records records-wide" aria-busy={busy}>
          <caption>{caption}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="name">{view === 'products' ? t('Producto') : t('Categoría')}</SortHeader>
              <SortHeader sort={sort} id="sales" className="num">{t('Vendido')}</SortHeader>
              <SortHeader sort={sort} id="returned" className="num">{t('Devoluciones')}</SortHeader>
              <SortHeader sort={sort} id="cancelled" className="num">{t('Anulaciones')}</SortHeader>
              <SortHeader sort={sort} id="amount" className="num">{t('Devuelto y anulado')}</SortHeader>
              <SortHeader sort={sort} id="rate" className="num">{t('Tasa')}</SortHeader>
              {priced && <SortHeader sort={sort} id="price_discounts" className="num">{t('Descuento en el precio')}</SortHeader>}
            </tr>
          </thead>
          <tbody>
            {rows.map(({ key, name, ref, to, figures: f }) => (
              <tr key={key}>
                <td className="product-name cell-title">
                  {to ? <Link to={to}>{name}</Link> : name}
                  <small>
                    {ref !== undefined && `${ref} · `}
                    {tn('{n} venta', '{n} ventas', { n: f.sale_lines })}
                  </small>
                </td>
                <td className="num" data-label={t('Vendido')}>{formatAmount(f.sales)}</td>
                <td className="num" data-label={t('Devoluciones')}>{formatAmount(f.returned)}</td>
                <td className="num" data-label={t('Anulaciones')}>{formatAmount(f.cancelled)}</td>
                <td className="num" data-label={t('Devuelto y anulado')}>{formatAmount(f.undone)}</td>
                <td className="num" data-label={t('Tasa')}>{f.rate_pct === null ? '—' : formatPercent(f.rate_pct)}</td>
                {priced && (
                  <td className="num" data-label={t('Descuento en el precio')}>
                    {f.price_discounts === null ? '—' : formatAmount(f.price_discounts)}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.some(({ figures: f }) => f.rate_pct === null) && (
        <p className="muted small">{t('— Sin tasa: con menos de 10 ventas no dice nada.')}</p>
      )}
    </>
  )
}
