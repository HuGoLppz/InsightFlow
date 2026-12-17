/**
 * Pantalla «Productos» (InsightFlow.md §7.2, D34 y D35), con el filtro por país
 * de §7.3.
 *
 * Por moneda (D24): lo que suman los productos y lo que la lista no incluye
 * (descuentos y ventas sin código), la evolución del producto elegido y la lista,
 * por ventas netas o por unidades. El país va en la dirección (`?pais=`), para
 * llegar desde «Países». Todas las cifras llegan de la API.
 */

import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useState } from 'react'
import { useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CurrencyProducts, ProductOrder, ProductSales } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import {
  countryFromKey, formatAmount, formatCountry, formatDate, formatInteger, formatQuantity,
} from '../../format'
import { Definitions } from '../geography/CountriesPage'
import { NoSales } from '../panel/PanelPage'
import { autoGranularity, type Granularity, type Period } from '../panel/period'
import { PeriodBar } from '../panel/PeriodBar'
import { usePeriod } from '../panel/usePeriod'
import '../panel/Panel.css'
import '../customers/Customers.css'
import '../geography/Analysis.css'

const EvolutionChart = lazy(() => import('../panel/EvolutionChart').then((m) => ({ default: m.EvolutionChart })))

const PAGE_SIZE = 50

const ORDERS: { id: ProductOrder, label: string }[] = [
  { id: 'net_sales', label: 'Ventas netas' },
  { id: 'units', label: 'Unidades' },
]

export function ProductsPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({
    queryKey: ['coverage', company.id],
    queryFn: () => api.getCoverage(company.id),
  })

  return (
    <>
      <header className="page-header">
        <h1>Productos</h1>
        <p className="muted">Ventas confirmadas de {company.name} por producto, y la evolución de cada uno.</p>
      </header>
      {coverage.isPending && <p className="muted">Cargando…</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (coverage.data.first_day && coverage.data.last_day
        ? <ProductsBody company={company} first={coverage.data.first_day} last={coverage.data.last_day} />
        : <NoSales company={company} />)}
    </>
  )
}

function ProductsBody({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const country = params.get('pais') ?? undefined
  const [order, setOrder] = useState<ProductOrder>('net_sales')
  const [chosenGranularity, setChosenGranularity] = useState<Granularity | null>(null)
  const periodState = usePeriod({ first, last }, 'last12m', () => setChosenGranularity(null))
  const { period } = periodState
  const granularity = chosenGranularity ?? autoGranularity(period)

  const summary = useQuery({
    queryKey: ['product-summary', company.id, period.from, period.to, country],
    queryFn: () => api.getProductSummary(company.id, period, country),
    placeholderData: keepPreviousData,
  })
  const blocks = summary.data?.by_currency ?? []

  return (
    <div className="stack panel">
      <PeriodBar state={periodState} />
      <div className="card analysis-controls">
        <CountryFilter company={company} period={period} value={country}
                       onChange={(key) => setParams(key ? { pais: key } : {})} />
        <div className="field">
          <span className="field-label" id="order-label">Ordenar por</span>
          <div className="segmented" role="group" aria-labelledby="order-label">
            {ORDERS.map(({ id, label }) => (
              <button key={id} type="button" className="segmented-item" aria-pressed={order === id}
                      onClick={() => setOrder(id)}>
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>
      <ErrorMessage error={summary.error} />
      {summary.data && (
        <div className="stack" aria-busy={summary.isFetching}>
          <p className="period-summary">
            <strong>{formatDate(summary.data.date_from)} – {formatDate(summary.data.date_to)}</strong>
            {country && <span className="muted"> · Solo {formatCountry(countryFromKey(country))}</span>}
          </p>
          {blocks.length === 0 && <div className="notice">No hay ventas confirmadas en este periodo.</div>}
          {blocks.length > 1 && (
            <div className="notice">
              Hay ventas en {blocks.length} monedas. Cada una se muestra aparte: los importes de
              monedas distintas no se convierten ni se suman.
            </div>
          )}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} block={block}
                           country={country} order={order} granularity={granularity}
                           onGranularity={setChosenGranularity} />
          ))}
          <Definitions definitions={summary.data.definitions} />
        </div>
      )}
    </div>
  )
}

/** Los países con ventas en el periodo, de todas las monedas, y el de la dirección. */
function CountryFilter({ company, period, value, onChange }: {
  company: Company, period: Period, value: string | undefined, onChange: (key: string | undefined) => void,
}) {
  const api = useApi()
  const countries = useQuery({
    queryKey: ['countries', company.id, period.from, period.to],
    queryFn: () => api.listCountries(company.id, period),
    placeholderData: keepPreviousData,
  })
  const keys = new Set(countries.data?.by_currency.flatMap((b) => b.countries.map((c) => c.key)) ?? [])
  if (value) keys.add(value)
  const options = [...keys]
    .map((key) => ({ key, name: formatCountry(countryFromKey(key)) }))
    .sort((a, b) => a.name.localeCompare(b.name, 'es'))

  return (
    <div className="field">
      <label htmlFor="product-country">País</label>
      <select id="product-country" className="select" value={value ?? ''}
              onChange={(e) => onChange(e.target.value || undefined)}>
        <option value="">Todos los países</option>
        {options.map(({ key, name }) => <option key={key} value={key}>{name}</option>)}
      </select>
    </div>
  )
}

function CurrencyBlock({ company, period, block, country, order, granularity, onGranularity }: {
  company: Company, period: Period, block: CurrencyProducts, country: string | undefined,
  order: ProductOrder, granularity: Granularity, onGranularity: (g: Granularity) => void,
}) {
  const api = useApi()
  const [chosen, setChosen] = useState<string | null>(null)
  const products = useInfiniteQuery({
    queryKey: ['products', company.id, block.currency, period.from, period.to, order, country],
    queryFn: ({ pageParam }) => api.listProducts(company.id, period, block.currency, {
      order, country, cursor: pageParam, limit: PAGE_SIZE,
    }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = products.data?.pages.flatMap((page) => page.items) ?? []
  const selected = items.find((p) => p.product_ref === chosen) ?? items[0]
  const evolution = useQuery({
    queryKey: ['product-evolution', company.id, block.currency, selected?.product_ref, period.from,
               period.to, granularity, country],
    queryFn: () => api.getProductEvolution(company.id, period, block.currency, selected!.product_ref,
                                           granularity, country),
    enabled: selected !== undefined,
    placeholderData: keepPreviousData,
  })
  const headingId = `products-${block.currency}`

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId}>Productos en {block.currency}</h2>
      <p className="muted small">
        {formatInteger(block.products)} {block.products === 1 ? 'producto' : 'productos'} con
        {' '}{formatAmount(block.net_sales, block.currency)} de ventas netas. No incluyen los descuentos
        ({formatAmount(block.discounts, block.currency)}), que no son de ningún producto
        {block.lines_without_product > 0 && (
          <>, ni {formatInteger(block.lines_without_product)}
            {block.lines_without_product === 1 ? ' línea' : ' líneas'} sin código de producto
            ({formatAmount(block.net_sales_without_product, block.currency)})</>
        )}.
      </p>
      {selected && (
        <Suspense fallback={<div className="card chart-placeholder muted">Cargando el gráfico…</div>}>
          <EvolutionChart
            currency={block.currency} title={`Evolución de las ventas netas: ${label(selected)}`}
            series={evolution.data} period={period} granularity={granularity} onGranularity={onGranularity}
            definition={undefined} loading={evolution.isFetching} error={evolution.error} />
        </Suspense>
      )}
      <ErrorMessage error={products.error} />
      <div className="table-wrap">
        <table className="table" aria-busy={products.isFetching}>
          <caption>
            Productos en {block.currency}, de más a menos {order === 'units' ? 'unidades' : 'ventas netas'}
          </caption>
          <thead>
            <tr>
              <th scope="col" className="num">#</th>
              <th scope="col">Producto</th>
              <th scope="col" className="num">Unidades</th>
              <th scope="col" className="num">Ventas netas</th>
            </tr>
          </thead>
          <tbody>
            {items.map((p, i) => (
              <ProductRow key={p.product_ref} position={i + 1} product={p}
                          selected={p.product_ref === selected?.product_ref} onSelect={setChosen} />
            ))}
            {products.isSuccess && items.length === 0 && (
              <tr><td colSpan={4} className="muted">No hay productos que mostrar.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {products.isPending && <p className="muted">Cargando productos…</p>}
      {products.hasNextPage && (
        <div>
          <button type="button" className="btn btn-secondary" disabled={products.isFetchingNextPage}
                  onClick={() => void products.fetchNextPage()}>
            Ver más productos
          </button>
        </div>
      )}
    </section>
  )
}

function ProductRow({ position, product, selected, onSelect }: {
  position: number, product: ProductSales, selected: boolean, onSelect: (ref: string) => void,
}) {
  return (
    <tr className={selected ? 'row-selected' : undefined}>
      <td className="num muted">{formatInteger(position)}</td>
      <td className="product-name">
        <button type="button" className="link-button" aria-pressed={selected}
                aria-label={`Ver la evolución de ${label(product)}`} onClick={() => onSelect(product.product_ref)}>
          {label(product)}
        </button>
        <small>
          {product.product_ref}
          {product.names > 1 && ` · ${formatInteger(product.names)} descripciones`}
        </small>
      </td>
      <td className="num">{product.units === null ? '—' : formatQuantity(product.units)}</td>
      <td className="num">{formatAmount(product.net_sales)}</td>
    </tr>
  )
}

function label(product: ProductSales): string {
  return product.product_name ?? product.product_ref
}
