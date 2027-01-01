/**
 * Pantalla «Existencias» (D102): lo que hay según el último archivo, lo que está parado, lo que
 * se acaba y lo que se vende y no está en la lista. Todas las cifras llegan de la API.
 */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Fragment, useId, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { ExportFormat, StockFilters } from '../../api/client'
import type { Company, Stock, StockItem, StockSnapshot } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ChoiceMenu, ControlBar } from '../../components/ControlBar'
import { ErrorMessage } from '../../components/ErrorMessage'
import { FilterIcon } from '../../components/icons'
import { Popover } from '../../components/Popover'
import { useScreen } from '../../components/useScreen'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import { formatAmount, formatDate, formatDateTime, formatInteger, formatMoney, formatPercent, formatQuantity } from '../../format'
import { canExport, canImport, canRevert } from '../../permissions'
import { Definitions } from '../geography/CountriesPage'
import { useProductLink } from '../products/productLink'
import '../../components/ExportButtons.css'
import '../panel/Panel.css'
import { ReorderSection } from './ReorderSection'
import { StockUpload } from './StockUpload'
import './Stock.css'
import { t, options, tn } from '../../i18n'

const PAGE_SIZE = 25
// Las dos listas que piden hacer algo van primero y son cortas.
const SHORT = 8
const COVERAGE = 14

type Order = 'name' | 'quantity' | 'value' | 'sold' | 'coverage' | 'sell_through'

const ORDERS = options<SortOption<Order>, 'label' | 'noun'>([
  { id: 'value', label: 'Valor', noun: 'valor', type: 'number' },
  { id: 'quantity', label: 'Existencias', noun: 'existencias', type: 'number' },
  { id: 'sold', label: 'Vendidas en 90 días', noun: 'unidades vendidas', type: 'number' },
  { id: 'coverage', label: 'Cobertura', noun: 'días de cobertura', type: 'number', first: 'asc' },
  { id: 'sell_through', label: 'Vendido@@porcentaje', noun: 'porcentaje vendido', type: 'number' },
  { id: 'name', label: 'Producto', noun: 'nombre', type: 'text' },
], 'label', 'noun')

const name = (p: { product_ref: string, product_name: string | null }) => p.product_name ?? p.product_ref

export function StockPage({ company }: { company: Company }) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const [uploading, setUploading] = useState(false)
  const days = Number(params.get('dias'))
  const filters: StockFilters = {
    store: params.get('tienda') ?? undefined,
    category: params.get('categoria') ?? undefined,
    coverage_days: Number.isInteger(days) && days >= 1 && days <= 365 ? days : COVERAGE,
  }
  const stock = useQuery({
    queryKey: ['stock', company.id, 'view', filters],
    queryFn: () => api.getStock(company.id, filters),
    placeholderData: keepPreviousData,
  })
  const data = stock.data

  function setParam(param: string, value: string) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      if (value) next.set(param, value)
      else next.delete(param)
      return next
    }, { replace: true })
  }

  return (
    <>
      <PageHeader title={t('Existencias')}>
        <p>{t('Lo que hay en {name}, comparado con lo que se vende.', { name: company.name })}</p>
      </PageHeader>
      {stock.isPending && <Loading shape="page" />}
      <ErrorMessage error={stock.error} />
      {data && (
        <div className="stack panel stock" aria-busy={stock.isFetching}>
          {data.snapshot !== null && <FiltersBar stock={data} filters={filters} onChange={setParam} />}
          {data.snapshot === null && (
            <div className="notice">
              {t('Todavía no hay existencias. Sube un archivo con lo que hay de cada producto y verás su valor, lo que está parado y lo que se va a acabar.')}
              {!canImport(company) && ` ${t('Lo puede subir quien tenga permiso para importar.')}`}
            </div>
          )}
          {data.snapshot !== null && (
            <div className="stock-top">
              <SnapshotLine company={company} snapshot={data.snapshot} />
              {canImport(company) && !uploading && (
                <button type="button" className="btn btn-secondary" onClick={() => setUploading(true)}>
                  {t('Subir otro archivo')}
                </button>
              )}
            </div>
          )}
          {canImport(company) && (data.snapshot === null || uploading) && (
            <StockUpload company={company} onSaved={() => setUploading(false)} />
          )}
          {data.snapshot !== null && (
            <>
              <Warnings stock={data} />
              <Answer stock={data} />
              <Summary stock={data} />
              <ReorderSection company={company} store={filters.store} />
              <div className="stock-lists">
                <RunningOutSection company={company} stock={data} />
                <StoppedSection company={company} stock={data} />
              </div>
              <ItemsSection company={company} stock={data} filters={filters} />
              <MissingSection company={company} stock={data} />
              <History company={company} />
              <Definitions definitions={data.definitions} names={{
                value: t('Valor'), stopped: t('Parado'), coverage: t('Días que quedan'), sell_through: t('Porcentaje vendido'),
                short_history: t('Con poca historia'), missing: t('Sin existencias en el archivo'),
              }} />
            </>
          )}
        </div>
      )}
    </>
  )
}

function SnapshotLine({ company, snapshot }: { company: Company, snapshot: StockSnapshot }) {
  return (
    <p className="period-summary">
      <strong>{t('Foto del {date}', { date: formatDate(snapshot.snapshot_date) })}</strong>
      {' '}· {snapshot.uploaded_with_key
        ? t('{file}, subido el {date} con la clave «{name}»', {
          file: snapshot.filename, date: formatDateTime(snapshot.created_at, company.timezone), name: snapshot.uploaded_with_key })
        : snapshot.created_by
        ? t('{file}, subido el {date} por {name}', {
          file: snapshot.filename, date: formatDateTime(snapshot.created_at, company.timezone), name: snapshot.created_by })
        : t('{file}, subido el {date}', {
          file: snapshot.filename, date: formatDateTime(snapshot.created_at, company.timezone) })}
    </p>
  )
}

function Warnings({ stock }: { stock: Stock }) {
  return (
    <>
      {stock.sales_behind && (
        <div className="notice">
          {stock.last_sale_date
            ? t('Las ventas solo llegan hasta el {date}, antes de la foto. Importa las que faltan para que las cifras sean ciertas.',
                { date: formatDate(stock.last_sale_date) })
            : t('No hay ventas importadas: no se puede saber qué está parado ni para cuántos días hay.')}
        </div>
      )}
      {stock.days_used === null && (
        <div className="notice">
          {t('Hay menos de 30 días de ventas antes de la foto ({days}): todavía no se calculan la cobertura, el porcentaje vendido ni lo parado.',
             { days: formatInteger(stock.history_days) })}
        </div>
      )}
      {stock.days_used !== null && stock.days_used < 90 && (
        <div className="notice">
          {t('Hay menos de 90 días de ventas antes de la foto: el ritmo se calcula con los {days} días que hay.',
             { days: formatInteger(stock.days_used) })}
        </div>
      )}
    </>
  )
}

type FilterProps = { stock: Stock, filters: StockFilters, onChange: (param: string, value: string) => void }

/** Los filtros, en la misma fila que en las demás pantallas. En un móvil, dentro de un solo botón. */
function FiltersBar(props: FilterProps) {
  const { stock, filters, onChange } = props
  const phone = useScreen() === 'phone'
  const all = (label: string) => ({ id: '', label })
  if (phone) {
    const on = [filters.store, filters.category].filter(Boolean).length
    return (
      <ControlBar>
        <Popover title={t('Filtrar')} doneLabel={t('Ver resultados')}
                 label={<><FilterIcon /><span>{on > 0 ? t('Filtros ({n})', { n: on }) : t('Filtros')}</span></>}>
          <Filters {...props} />
        </Popover>
      </ControlBar>
    )
  }
  return (
    <ControlBar>
      {stock.stores.length > 0 && (
        <ChoiceMenu title={t('Tienda')} value={filters.store ?? ''} onChoose={(key) => onChange('tienda', key)}
                    options={[all(t('Todas las tiendas')), ...stock.stores.map((s) => ({ id: s.key, label: s.name ?? t('Sin tienda') }))]} />
      )}
      <ChoiceMenu title={t('Categoría')} value={filters.category ?? ''} onChoose={(key) => onChange('categoria', key)}
                  options={[all(t('Todas las categorías')),
                            ...stock.categories.map((c) => ({ id: c.key, label: c.name ?? t('Sin categoría') }))]} />
      <Popover title={t('Cuándo se acaba')} label={<span>{t('Se acaba: menos de {days} días', { days: filters.coverage_days! })}</span>}>
        <DaysField filters={filters} onChange={onChange} />
      </Popover>
    </ControlBar>
  )
}

function DaysField({ filters, onChange }: Omit<FilterProps, 'stock'>) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{t('Se acaba si hay para menos de (días)')}</label>
      <input id={id} type="number" className="input" min={1} max={365} inputMode="numeric"
             defaultValue={filters.coverage_days}
             onChange={(e) => {
               const value = Number(e.target.value)
               if (Number.isInteger(value) && value >= 1 && value <= 365) onChange('dias', String(value))
             }} />
    </div>
  )
}

function Filters({ stock, filters, onChange }: FilterProps) {
  const id = useId()
  return (
    <div className="stock-fields">
      {stock.stores.length > 0 && (
        <div className="field">
          <label htmlFor={`${id}-store`}>{t('Tienda')}</label>
          <select id={`${id}-store`} className="select" value={filters.store ?? ''}
                  onChange={(e) => onChange('tienda', e.target.value)}>
            <option value="">{t('Todas')}</option>
            {stock.stores.map((s) => <option key={s.key} value={s.key}>{s.name ?? t('Sin tienda')}</option>)}
          </select>
        </div>
      )}
      <div className="field">
        <label htmlFor={`${id}-category`}>{t('Categoría')}</label>
        <select id={`${id}-category`} className="select" value={filters.category ?? ''}
                onChange={(e) => onChange('categoria', e.target.value)}>
          <option value="">{t('Todas')}</option>
          {stock.categories.map((c) => <option key={c.key} value={c.key}>{c.name ?? t('Sin categoría')}</option>)}
        </select>
      </div>
      <DaysField filters={filters} onChange={onChange} />
    </div>
  )
}

/** Lo que hay que mirar, en una frase. Sin ritmo de venta no se sabe, y lo dicen los avisos. */
function Answer({ stock }: { stock: Stock }) {
  if (stock.days_used === null) return null
  const ending = stock.items.filter((item) => item.running_out).length
  return (
    <p className="stock-answer">
      {ending === 0 ? t('Nada se acaba en menos de {days} días.', { days: stock.coverage_days })
        : tn('{n} producto está agotado o se acaba en menos de {days} días.', '{n} productos están agotados o se acaban en menos de {days} días.',
             { n: ending, days: stock.coverage_days })}{' '}
      {stock.stopped_products === 0 ? t('No hay ningún producto parado.')
        : tn('Hay {n} producto parado', 'Hay {n} productos parados', { n: stock.stopped_products })}
      {stock.stopped_products > 0 && stock.stopped_value.map((v, index) => (
        <Fragment key={v.currency}>{index > 0 ? ' + ' : ', '}{formatMoney(v.value, v.currency)}</Fragment>
      ))}
      {stock.stopped_products > 0 && '.'}
    </p>
  )
}

function Tile({ label, children }: { label: string, children: ReactNode }) {
  const id = useId()
  return (
    <div role="group" aria-labelledby={id} className="kpi">
      <span id={id} className="kpi-label">{label}</span>
      {children}
    </div>
  )
}

const Figure = ({ value }: { value: string }) => (
  <p className="kpi-value">
    <span className="kpi-number">{value}</span>
  </p>
)

function Summary({ stock }: { stock: Stock }) {
  return (
    <>
      <div className="stock-figures">
        <div className="kpi-grid">
          <Tile label={t('Valor de las existencias')}>
            {stock.value.length === 0
              ? <p className="kpi-value kpi-value-missing">{t('No disponible')}</p>
              : stock.value.map((v) => <Figure key={v.currency} value={formatAmount(v.value, v.currency)} />)}
            {stock.value.length === 0 && <p className="kpi-reason">{t('No hay coste de ningún producto.')}</p>}
          </Tile>
          <Tile label={t('Unidades')}>
            <Figure value={formatQuantity(stock.units)} />
            <p className="kpi-reason">{t('Productos en la foto: {products}.', { products: formatInteger(stock.products) })}</p>
          </Tile>
          <Tile label={t('Productos parados')}>
            <Figure value={formatInteger(stock.stopped_products)} />
            {stock.stopped_value.map((v) => (
              <p key={v.currency} className="kpi-reason">{t('Suponen {amount}.', { amount: formatAmount(v.value, v.currency) })}</p>
            ))}
          </Tile>
        </div>
      </div>
      {stock.costs_from_sales > 0 && (
        <p className="muted small">
          {t('Productos valorados con el último coste de sus ventas, porque el archivo no lo trae: {products}.',
             { products: formatInteger(stock.costs_from_sales) })}
        </p>
      )}
      {stock.products_without_value > 0 && (
        <p className="muted small">
          {t('Productos sin valor, porque no hay coste en el archivo ni en las ventas: {products}. No están en el total.',
             { products: formatInteger(stock.products_without_value) })}
        </p>
      )}
      {stock.negative_products > 0 && (
        <p className="muted small">
          {t('Productos con cantidad negativa, que conviene revisar y no cuentan en el valor: {products}.',
             { products: formatInteger(stock.negative_products) })}
        </p>
      )}
    </>
  )
}

const money = (item: StockItem) =>
  item.value !== null && item.currency !== null ? formatAmount(item.value, item.currency) : t('Sin valor')

/** El nombre lleva a la ficha si se sabe en qué moneda mirarla y ha tenido ventas. */
function ProductCell({ company, stock, item }: {
  company: Company, stock: Stock,
  item: { product_ref: string, product_name: string | null, currency?: string | null, never_sold?: boolean },
}) {
  const link = useProductLink(company)
  const currency = item.currency ?? (stock.value.length === 1 ? stock.value[0].currency : null)
  return (
    <th scope="row" className="cell-title">
      {currency && !item.never_sold ? <Link to={link(item.product_ref, item.product_name, currency)}>{name(item)}</Link> : name(item)}
      <span className="muted small"> {item.product_ref}</span>
    </th>
  )
}

function Section({ title, hint, children }: { title: string, hint: string, children: ReactNode }) {
  const id = useId()
  return (
    <section aria-labelledby={id} className="stack-sm">
      <h2 id={id}>{title}</h2>
      <p className="muted small">{hint}</p>
      {children}
    </section>
  )
}

/** Las dos listas cortas: las primeras filas y «Ver más». */
function useShown<Row>(rows: Row[], first = PAGE_SIZE) {
  const [shown, setShown] = useState(first)
  return {
    rows: rows.slice(0, shown),
    more: rows.length > shown && (
      <div>
        <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + PAGE_SIZE)}>
          {t('Ver más productos')}
        </button>
      </div>
    ),
  }
}

function StoppedSection({ company, stock }: { company: Company, stock: Stock }) {
  // Lo que más dinero tiene parado, primero.
  const list = useShown(stock.items.filter((i) => i.stopped)
    .sort((a, b) => Number(b.value ?? -1) - Number(a.value ?? -1)), SHORT)
  return (
    <Section title={t('Parados')} hint={t('Hay existencias y no se han vendido en los 90 días anteriores a la foto.')}>
      {list.rows.length === 0 ? <p className="muted">{t('No hay ningún producto parado.')}</p> : (
        <div className="table-wrap">
          <table className="table table-records">
            <caption>{t('Productos parados, de más a menos valor')}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Producto')}</th>
                <th scope="col" className="num">{t('Existencias')}</th>
                <th scope="col" className="num">{t('Valor')}</th>
                <th scope="col" className="num">{t('Sin venderse')}</th>
              </tr>
            </thead>
            <tbody>
              {list.rows.map((item) => (
                <tr key={item.product_ref}>
                  <ProductCell company={company} stock={stock} item={item} />
                  <td className="num" data-label={t('Existencias')}>{formatQuantity(item.quantity)}</td>
                  <td className="num cell-main" data-label={t('Valor')}>{money(item)}</td>
                  <td className="num" data-label={t('Sin venderse')}>
                    {item.days_without_sale === null ? t('Nunca se ha vendido') : tn('{n} días', '{n} días', { n: item.days_without_sale })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.more}
    </Section>
  )
}

function RunningOutSection({ company, stock }: { company: Company, stock: Stock }) {
  const list = useShown(stock.items.filter((i) => i.running_out)
    .sort((a, b) => Number(a.coverage_days) - Number(b.coverage_days)), SHORT)
  return (
    <Section title={t('Se acaban antes')}
             hint={t('Al ritmo de venta de antes de la foto, hay para menos de {days} días.', { days: stock.coverage_days })}>
      {list.rows.length === 0 ? <p className="muted">{t('Ningún producto se acaba en ese plazo.')}</p> : (
        <div className="table-wrap">
          <table className="table table-records">
            <caption>{t('Productos que se acaban antes, del más urgente al menos')}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Producto')}</th>
                <th scope="col" className="num">{t('Existencias')}</th>
                <th scope="col" className="num">{t('Vendidas en 90 días')}</th>
                <th scope="col" className="num">{t('Días que quedan')}</th>
              </tr>
            </thead>
            <tbody>
              {list.rows.map((item) => (
                <tr key={item.product_ref}>
                  <ProductCell company={company} stock={stock} item={item} />
                  <td className="num" data-label={t('Existencias')}>{formatQuantity(item.quantity)}</td>
                  <td className="num" data-label={t('Vendidas en 90 días')}>{formatQuantity(item.units_sold ?? '0')}</td>
                  <td className="num cell-main" data-label={t('Días que quedan')}>{formatQuantity(item.coverage_days ?? '0')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.more}
    </Section>
  )
}

function state(item: StockItem): string {
  if (item.negative) return t('Cantidad negativa')
  if (item.stopped) return t('Parado')
  if (item.running_out) return t('Se acaba')
  return ''
}

const figure = (value: string | null) => value === null ? null : Number(value)

function ItemsSection({ company, stock, filters }: { company: Company, stock: Stock, filters: StockFilters }) {
  const api = useApi()
  const sort = useSort<Order>('orden', ORDERS, 'value')
  const sorted = sortRows(stock.items, sort, {
    name: (i) => name(i),
    quantity: (i) => Number(i.quantity),
    value: (i) => figure(i.value),
    sold: (i) => figure(i.units_sold),
    coverage: (i) => figure(i.coverage_days),
    sell_through: (i) => figure(i.sell_through),
  })
  const list = useShown(sorted)
  const download = useMutation({
    mutationFn: (format: ExportFormat) => api.exportStock(company.id, filters, format),
    onSuccess: ({ blob, filename }) => {
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 10_000)
    },
  })

  return (
    <Section title={t('Todos los productos')} hint={t('Los productos de la foto, con lo que se ha vendido de cada uno.')}>
      {canExport(company) && (
        <div className="export-buttons" role="group" aria-label={t('Exportar las existencias')}>
          <span className="muted small" aria-hidden="true">{t('Exportar')}</span>
          <button type="button" className="btn btn-secondary btn-sm" disabled={download.isPending}
                  onClick={() => download.mutate('xlsx')}>Excel</button> {/* i18n: no */}
          <button type="button" className="btn btn-secondary btn-sm" disabled={download.isPending}
                  onClick={() => download.mutate('csv')}>CSV</button> {/* i18n: no */}
        </div>
      )}
      <ErrorMessage error={download.error} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('existencias')} />
        <table className="table table-records records-wide">
          <caption>{t('Existencias, {order}', { order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="name">{t('Producto')}</SortHeader>
              <SortHeader sort={sort} id="quantity" className="num">{t('Existencias')}</SortHeader>
              <SortHeader sort={sort} id="value" className="num">{t('Valor')}</SortHeader>
              <SortHeader sort={sort} id="sold" className="num">{t('Vendidas en 90 días')}</SortHeader>
              <SortHeader sort={sort} id="coverage" className="num">{t('Días que quedan')}</SortHeader>
              <SortHeader sort={sort} id="sell_through" className="num">{t('Vendido@@porcentaje')}</SortHeader>
              <th scope="col">{t('Estado')}</th>
            </tr>
          </thead>
          <tbody>
            {list.rows.map((item) => (
              <tr key={item.product_ref}>
                <ProductCell company={company} stock={stock} item={item} />
                <td className="num" data-label={t('Existencias')}>{formatQuantity(item.quantity)}</td>
                <td className="num cell-main" data-label={t('Valor')}>{money(item)}</td>
                <td className="num" data-label={t('Vendidas en 90 días')}>
                  {item.units_sold === null ? t('Sin dato') : formatQuantity(item.units_sold)}
                </td>
                <td className="num" data-label={t('Días que quedan')}>
                  {item.coverage_days === null ? t('Sin dato') : t('{days} días', { days: formatQuantity(item.coverage_days) })}
                </td>
                <td className="num" data-label={t('Vendido@@porcentaje')}>
                  {item.sell_through === null ? t('Sin dato') : formatPercent(item.sell_through)}
                </td>
                <td data-label={t('Estado')}>{state(item)}</td>
              </tr>
            ))}
            {stock.items.length === 0 && (
              <tr><td colSpan={7} className="muted">{t('No hay productos que mostrar.')}</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {list.more}
    </Section>
  )
}

function MissingSection({ company, stock }: { company: Company, stock: Stock }) {
  const list = useShown(stock.missing, SHORT)
  if (stock.missing.length === 0) return null
  return (
    <Section title={t('Se venden y no están en la lista')}
             hint={t('Tienen ventas en los 90 días anteriores a la foto, pero no salen en el archivo.')}>
      <div className="table-wrap">
        <table className="table table-records records-narrow">
          <caption>{t('Productos vendidos que faltan en el archivo, de más a menos unidades')}</caption>
          <thead>
            <tr>
              <th scope="col">{t('Producto')}</th>
              <th scope="col" className="num">{t('Vendidas en 90 días')}</th>
            </tr>
          </thead>
          <tbody>
            {list.rows.map((item) => (
              <tr key={item.product_ref}>
                <ProductCell company={company} stock={stock} item={item} />
                <td className="num cell-main" data-label={t('Vendidas en 90 días')}>
                  {item.units_sold === null ? t('Sin dato') : formatQuantity(item.units_sold)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {list.more}
    </Section>
  )
}

/** Las fotos que se conservan, con la posibilidad de borrar una. */
function History({ company }: { company: Company }) {
  const api = useApi()
  const client = useQueryClient()
  const snapshots = useQuery({
    queryKey: ['stock', company.id, 'snapshots'],
    queryFn: () => api.listStockSnapshots(company.id),
  })
  const [doomed, setDoomed] = useState<StockSnapshot | null>(null)
  const remove = useMutation({
    mutationFn: (snapshot: StockSnapshot) => api.deleteStockSnapshot(company.id, snapshot.id),
    onSuccess: async () => {
      setDoomed(null)
      await client.invalidateQueries({ queryKey: ['stock', company.id] })
    },
  })

  return (
    <details className="card definitions">
      <summary>{t('Fotos guardadas')}</summary>
      <p className="muted small">{t('Se conservan las 12 últimas. La primera es la que se usa.')}</p>
      <ErrorMessage error={snapshots.error} />
      <ul className="stock-history">
        {snapshots.data?.map((snapshot) => (
          <li key={snapshot.id}>
            <span>{t('Foto del {date}', { date: formatDate(snapshot.snapshot_date) })} · {snapshot.filename}</span>
            {canRevert(company) && (
              <button type="button" className="btn btn-secondary btn-sm"
                      aria-label={t('Borrar la foto del {date}, {file}', { date: formatDate(snapshot.snapshot_date), file: snapshot.filename })}
                      onClick={() => { remove.reset(); setDoomed(snapshot) }}>
                {t('Borrar')}
              </button>
            )}
          </li>
        ))}
      </ul>
      {doomed && (
        <ConfirmDialog title={t('Borrar esta foto de existencias')} confirmLabel={t('Borrar la foto')} busy={remove.isPending}
                       error={remove.error} onConfirm={() => remove.mutate(doomed)} onCancel={() => setDoomed(null)}>
          <p>
            {t('Se borra la foto del {date} ({file}). No se puede deshacer. Las ventas no cambian.',
               { date: formatDate(doomed.snapshot_date), file: doomed.filename })}
          </p>
        </ConfirmDialog>
      )}
    </details>
  )
}
