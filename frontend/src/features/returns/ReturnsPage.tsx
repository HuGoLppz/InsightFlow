/**
 * Pantalla «Devoluciones» (IMPROVEMENTS.md, mejora 11; D78): cuánto se devuelve, se anula y se
 * descuenta, por periodo y por producto o, con `?ver=categorias`, por categoría.
 *
 * Por moneda (D24). Las devoluciones y las anulaciones van siempre por separado. Todas las
 * cifras, también la tasa, llegan de la API.
 */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useId, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CurrencyReturns, ReturnFigures, ReturnOrder } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatInteger, formatPercent } from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { ViewSwitch } from '../geography/ViewSwitch'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, GRANULARITIES, type Granularity } from '../panel/period'
import { PeriodBar } from '../panel/PeriodBar'
import { usePeriod } from '../panel/usePeriod'
import '../panel/Panel.css'
import '../customers/Customers.css'
import '../geography/Analysis.css'
import './Returns.css'

const ReturnsChart = lazy(() => import('./ReturnsChart').then((m) => ({ default: m.ReturnsChart })))

const PAGE_SIZE = 50

const VIEWS = [{ id: 'productos', label: 'Productos' }, { id: 'categorias', label: 'Categorías' }] as const

const ORDERS: { id: ReturnOrder, label: string, caption: string }[] = [
  { id: 'amount', label: 'Importe', caption: 'importe devuelto y anulado' },
  { id: 'rate', label: 'Tasa', caption: 'tasa de devolución' },
  { id: 'price_discounts', label: 'Descuento en el precio', caption: 'descuento en el precio' },
]

export function ReturnsPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>Devoluciones</h1>
        <p className="muted">
          Cuánto se devuelve, se anula y se descuenta de las ventas confirmadas de {company.name}.
        </p>
      </header>
      {coverage.isPending && <p className="muted">Cargando…</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <ReturnsBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        : <NoSales company={company} />)}
    </>
  )
}

function ReturnsBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const [place, setPlace] = usePlace()
  const byCategory = params.get('ver') === 'categorias'
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  const periodState = usePeriod({ first, last }, 'last12m', () => setChosenGranularity(null))
  const period: Scope = { ...periodState.period, ...place }
  const summary = useQuery({
    queryKey: ['returns', company.id, period],
    queryFn: () => api.getReturns(company.id, period),
    placeholderData: keepPreviousData,
  })
  const blocks = summary.data?.by_currency ?? []

  function showCategories(show: boolean) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      if (show) next.set('ver', 'categorias')
      else next.delete('ver')
      return next
    })
  }

  return (
    <div className="stack panel">
      <PeriodBar state={periodState} />
      <div className="card analysis-controls">
        <ViewSwitch views={VIEWS} value={byCategory ? 'categorias' : 'productos'}
                    onChange={(id) => showCategories(id === 'categorias')} />
        <PlaceFilter company={company} period={period} value={place} onChange={setPlace} />
      </div>
      <ErrorMessage error={summary.error} />
      {summary.isPending && <p className="muted">Cargando…</p>}
      {summary.data && (
        <div className="stack customers" aria-busy={summary.isFetching}>
          <p className="period-summary">
            <strong>{formatDate(summary.data.date_from)} – {formatDate(summary.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={place} />
          </p>
          {blocks.length === 0 && <div className="notice">{noSalesMessage(place)}</div>}
          {blocks.length > 1 && (
            <div className="notice">
              Hay ventas en {blocks.length} monedas. Cada una se muestra aparte: los importes de
              monedas distintas no se convierten ni se suman.
            </div>
          )}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} block={block}
                           byCategory={byCategory}
                           granularity={chosenGranularity ?? autoGranularity(period)}
                           onGranularity={setChosenGranularity} />
          ))}
          <Definitions definitions={summary.data.definitions} />
        </div>
      )}
    </div>
  )
}

type BlockProps = { company: Company, period: Scope, block: CurrencyReturns }

function CurrencyBlock({ company, period, block, byCategory, granularity, onGranularity }: BlockProps & {
  byCategory: boolean, granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const { currency } = block
  const id = `returns-${currency}`
  return (
    <section aria-labelledby={id} className="currency-block">
      <h2 id={id}>Devoluciones en {currency}</h2>
      <div className="kpi-grid">
        <Tile name="Tasa de devolución">
          {block.rate_pct === null
            ? (
              <>
                <p className="kpi-value kpi-value-missing">No disponible</p>
                <p className="kpi-reason">Hacen falta al menos 10 ventas en el periodo.</p>
              </>
            )
            : (
              <>
                <p className="kpi-value"><span className="kpi-number">{formatPercent(block.rate_pct)}</span></p>
                <p className="kpi-reason">Devuelto y anulado, entre lo vendido.</p>
              </>
            )}
        </Tile>
        <AmountTile name="Devoluciones" amount={block.returned} currency={currency} />
        <AmountTile name="Anulaciones" amount={block.cancelled} currency={currency} />
        <AmountTile name="Descuentos" amount={block.discounts} currency={currency} />
      </div>
      <p className="muted small">
        Se vendió por {formatAmount(block.sales, currency)}. Restando las devoluciones, las anulaciones y
        los descuentos quedan {formatAmount(block.net_sales, currency)} de ventas netas.
        {block.price_discounts !== null && (
          <> Aparte, las ventas ya llevan
            restados {formatAmount(block.price_discounts, currency)} de descuentos en el precio, tal como vienen en el
            archivo: con impuestos, si sus precios los incluyen.</>
        )}
      </p>
      <Evolution company={company} period={period} block={block} granularity={granularity}
                 onGranularity={onGranularity} />
      {byCategory
        ? <Categories company={company} period={period} block={block} />
        : <Products company={company} period={period} block={block} />}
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
          <h3 id={id}>Evolución de lo devuelto y anulado</h3>
          <p className="muted small">Cada devolución y anulación, en el día en que se hizo.</p>
        </div>
        <div className="segmented" role="group" aria-label="Agrupar por">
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
        <Suspense fallback={<div className="chart-placeholder muted">Cargando el gráfico…</div>}>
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
  const [chosen, setChosen] = useState<ReturnOrder>('amount')
  const priced = block.price_discounts !== null
  // Al cambiar de periodo puede dejar de haber descuentos en el precio.
  const orders = ORDERS.filter(({ id }) => priced || id !== 'price_discounts')
  const order = orders.find(({ id }) => id === chosen) ?? orders[0]
  const products = useInfiniteQuery({
    queryKey: ['returned-products', company.id, currency, period, order.id],
    queryFn: ({ pageParam }) => api.listReturnedProducts(company.id, period, currency, {
      order: order.id, cursor: pageParam, limit: PAGE_SIZE,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = products.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <>
      <div className="field returns-order">
        <span className="field-label" id={`order-${currency}`}>Ordenar por</span>
        <div className="segmented" role="group" aria-labelledby={`order-${currency}`}>
          {orders.map(({ id, label }) => (
            <button key={id} type="button" className="segmented-item" aria-pressed={order.id === id}
                    onClick={() => setChosen(id)}>
              {label}
            </button>
          ))}
        </div>
      </div>
      <ErrorMessage error={products.error} />
      {products.isPending && <p className="muted">Cargando productos…</p>}
      {products.isSuccess && items.length === 0 && (
        <div className="notice">Ningún producto tiene devoluciones, anulaciones ni descuentos en el precio.</div>
      )}
      {items.length > 0 && (
        <FiguresTable
          caption={`Productos con devoluciones${priced ? ' o descuentos' : ''} en ${currency}, de más a menos ${order.caption}`}
          what="Producto" priced={priced} busy={products.isFetching}
          rows={items.map((p) => ({ key: p.product_ref, name: p.product_name ?? p.product_ref,
                                    ref: p.product_ref, figures: p }))} />
      )}
      {products.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={products.isFetchingNextPage}
                  onClick={() => void products.fetchNextPage()}>
            Ver más productos
          </button>
        </div>
      )}
      {Number(block.undone_without_product) !== 0 && (
        <p className="muted small">
          No están en la lista {formatAmount(block.undone_without_product, currency)} devueltos o anulados
          en líneas sin código de producto.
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
  const items = categories.data?.categories ?? []
  const anyCategory = items.some((c) => c.category !== null)

  return (
    <>
      <ErrorMessage error={categories.error} />
      {categories.isPending && <p className="muted">Cargando categorías…</p>}
      {categories.data && !anyCategory && (
        <div className="notice">
          Las ventas de este periodo no traen categoría. Si el archivo de origen la tiene, indica su columna
          en el perfil al importar.
        </div>
      )}
      {anyCategory && (
        <FiguresTable
          caption={`Categorías en ${currency}, de más a menos importe devuelto y anulado`} what="Categoría"
          priced={block.price_discounts !== null} busy={categories.isFetching}
          rows={items.map((c) => ({ key: c.key, name: c.category ?? 'Sin categoría', figures: c }))} />
      )}
    </>
  )
}

type Row = { key: string, name: string, ref?: string, figures: ReturnFigures }

function FiguresTable({ caption, what, rows, priced, busy }: {
  caption: string, what: string, rows: Row[], priced: boolean, busy: boolean,
}) {
  return (
    <>
      <div className="table-wrap">
        <table className="table" aria-busy={busy}>
          <caption>{caption}</caption>
          <thead>
            <tr>
              <th scope="col">{what}</th>
              <th scope="col" className="num">Vendido</th>
              <th scope="col" className="num">Devoluciones</th>
              <th scope="col" className="num">Anulaciones</th>
              <th scope="col" className="num">Tasa</th>
              {priced && <th scope="col" className="num">Descuento en el precio</th>}
            </tr>
          </thead>
          <tbody>
            {rows.map(({ key, name, ref, figures: f }) => (
              <tr key={key}>
                <td className="product-name">
                  {name}
                  <small>
                    {ref !== undefined && `${ref} · `}
                    {formatInteger(f.sale_lines)} {f.sale_lines === 1 ? 'venta' : 'ventas'}
                  </small>
                </td>
                <td className="num">{formatAmount(f.sales)}</td>
                <td className="num">{formatAmount(f.returned)}</td>
                <td className="num">{formatAmount(f.cancelled)}</td>
                <td className="num">{f.rate_pct === null ? '—' : formatPercent(f.rate_pct)}</td>
                {priced && <td className="num">{f.price_discounts === null ? '—' : formatAmount(f.price_discounts)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.some(({ figures: f }) => f.rate_pct === null) && (
        <p className="muted small">— Sin tasa: con menos de 10 ventas no dice nada.</p>
      )}
    </>
  )
}
