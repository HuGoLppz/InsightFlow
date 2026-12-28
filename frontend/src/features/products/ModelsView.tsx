/**
 * Ventas por modelo y, dentro del elegido, cada talla y color con sus existencias (D124). Es otra
 * vista de «Productos». El modelo sale de una columna del archivo: nunca del nombre.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useId, useState } from 'react'
import { useApi } from '../../api/context'
import type { CompareQuery } from '../../api/client'
import type { Company, CurrencyModels, ModelDetail, ModelSales } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import { formatAmount, formatDate, formatDateRange, formatInteger, formatQuantity } from '../../format'
import { options, t, tn } from '../../i18n'
import { ComparedCells, ComparedHeaders, ComparedLine, ComparisonNote } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { Definitions } from '../geography/CountriesPage'
import { PlaceSummary } from '../geography/PlaceFilter'
import { ShareCell } from '../geography/ShareCell'
import { noSalesMessage, type Scope } from '../geography/usePlace'
import { MarginCells, MarginHeaders, MarginLine } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'

const SHOWN = 50

const label = (model: ModelSales) => model.model ?? t('Sin modelo')

export function ModelsView({ company, period, compare }: { company: Company, period: Scope, compare: CompareQuery }) {
  const api = useApi()
  const models = useQuery({
    queryKey: ['models', company.id, period, compare],
    queryFn: () => api.listModels(company.id, period, compare),
    placeholderData: keepPreviousData,
  })
  const blocks = models.data?.by_currency ?? []
  const anyModel = blocks.some((block) => block.models.some((m) => m.model !== null))

  if (models.isPending) return <Loading shape="rows" text={t('Cargando modelos…')} />
  return (
    <>
      <ErrorMessage error={models.error} />
      {models.data && (
        <div className="stack" aria-busy={models.isFetching}>
          <p className="period-summary">
            <strong>{formatDateRange(models.data.date_from, models.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={period} />
          </p>
          <ComparisonNote comparison={models.data.comparison} />
          {blocks.length === 0 && <div className="notice">{noSalesMessage(period)}</div>}
          {blocks.length > 0 && !anyModel && (
            <div className="notice">
              {t('Las ventas de este periodo no traen modelo. Si el archivo de origen tiene una columna con el modelo, y otras con la talla o el color, indícalas en el perfil al importar; para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
            </div>
          )}
          {anyModel && blocks.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: blocks.length })}
            </div>
          )}
          {anyModel && blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} period={period} compare={compare} block={block} />
          ))}
          {anyModel && <Definitions definitions={models.data.definitions} />}
        </div>
      )}
    </>
  )
}

type ModelOrder = 'name' | 'products' | 'units' | 'net_sales' | 'share' | 'margin' | 'change'

const MODEL_ORDERS = options<SortOption<ModelOrder>, 'label' | 'noun'>([
  { id: 'net_sales', label: 'Ventas netas', noun: 'ventas netas', type: 'number' },
  { id: 'name', label: 'Modelo', noun: 'modelo', type: 'text' },
  { id: 'products', label: 'Productos', noun: 'productos', type: 'number' },
  { id: 'units', label: 'Unidades', noun: 'unidades', type: 'number' },
  { id: 'share', label: 'Peso', noun: 'peso', type: 'number' },
], 'label', 'noun')

function CurrencyBlock({ company, period, compare, block }: {
  company: Company, period: Scope, compare: CompareQuery, block: CurrencyModels,
}) {
  const { currency } = block
  const [chosen, setChosen] = useState<string | null>(null)
  const [shown, setShown] = useState(SHOWN)
  const withMargin = Boolean(block.margin)
  const withCompared = Boolean(block.compared)
  const sort = useSort<ModelOrder>('orden_categorias', [
    ...MODEL_ORDERS, ...(withMargin ? [MARGIN_SORT] : []), ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const sorted = sortRows(block.models, sort, {
    name: (m) => m.model, products: (m) => m.products, units: (m) => m.units, net_sales: (m) => m.net_sales,
    share: (m) => m.share_pct, margin: (m) => m.margin?.margin ?? null, change: (m) => m.compared?.change ?? null,
  })
  const named = block.models.filter((m) => m.model !== null)
  const selected = named.find((m) => m.key === chosen) ?? named[0]
  const headingId = useId()

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId}>{t('Modelos en {currency}', { currency })}</h2>
      <p className="muted small">
        {t('{amount} de ventas netas.', { amount: formatAmount(block.net_sales, currency) })}{' '}
        {t('No incluyen los descuentos ({discounts}), que no son de ningún producto.',
           { discounts: formatAmount(block.discounts, currency) })}
      </p>
      <ComparedLine compared={block.compared} currency={currency} />
      <MarginLine margin={block.margin} currency={currency} />
      {selected && <Variants company={company} period={period} currency={currency} model={selected} />}
      <ExportButtons company={company} table="models" what={t('modelos en {currency}', { currency })}
                     scope={period} currency={currency} query={compare} />
      <div className="table-wrap">
        <SortSelect sort={sort} what={t('modelos en {currency}', { currency })} />
        <table className={withMargin || withCompared ? 'table table-records records-wide' : 'table table-records'}>
          <caption>{t('Modelos en {currency}, {order}', { currency, order: sort.caption })}</caption>
          <thead>
            <tr>
              <SortHeader sort={sort} id="name">{t('Modelo')}</SortHeader>
              <SortHeader sort={sort} id="products" className="num">{t('Productos')}</SortHeader>
              <SortHeader sort={sort} id="units" className="num">{t('Unidades')}</SortHeader>
              <SortHeader sort={sort} id="net_sales" className="num">{t('Ventas netas')}</SortHeader>
              <SortHeader sort={sort} id="share">{t('Peso')}</SortHeader>
              {withCompared && <ComparedHeaders sort={sort} />}
              {withMargin && <MarginHeaders sort={sort} />}
            </tr>
          </thead>
          <tbody>
            {sorted.slice(0, shown).map((m) => (
              <tr key={m.key} className={m === selected ? 'row-selected' : undefined}>
                <td className="cell-title">
                  {m.model === null ? label(m) : (
                    <button type="button" className="link-button" aria-pressed={m === selected}
                            aria-label={t('Ver las tallas y colores de {name}', { name: label(m) })}
                            onClick={() => setChosen(m.key)}>
                      {label(m)}
                    </button>
                  )}
                </td>
                <td className="num" data-label={t('Productos')}>{formatInteger(m.products)}</td>
                <td className="num" data-label={t('Unidades')}>{m.units === null ? '—' : formatQuantity(m.units)}</td>
                <td className="num cell-main" data-unit={currency}>{formatAmount(m.net_sales)}</td>
                <td data-label={t('Peso')}><ShareCell share={m.share_pct} /></td>
                {withCompared && <ComparedCells compared={m.compared} />}
                {withMargin && <MarginCells margin={m.margin} currency={currency} />}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {block.models.length > shown && (
        <div>
          <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>
            {t('Ver más modelos')}
          </button>
        </div>
      )}
    </section>
  )
}

function Variants({ company, period, currency, model }: {
  company: Company, period: Scope, currency: string, model: ModelSales,
}) {
  const api = useApi()
  const id = useId()
  const detail = useQuery({
    queryKey: ['model', company.id, currency, model.key, period],
    queryFn: () => api.getModel(company.id, period, currency, model.key),
    placeholderData: keepPreviousData,
  })
  return (
    <section aria-labelledby={id} className="card stack-sm" aria-busy={detail.isFetching}>
      <h3 id={id} className="card-title">{t('Tallas y colores: {name}', { name: label(model) })}</h3>
      <ErrorMessage error={detail.error} />
      {detail.isPending && <Loading />}
      {detail.data?.key === model.key && <VariantsTable detail={detail.data} />}
    </section>
  )
}

function VariantsTable({ detail }: { detail: ModelDetail }) {
  const { currency, variants } = detail
  const [shown, setShown] = useState(SHOWN)
  const withSize = variants.some((v) => v.size !== null)
  const withColor = variants.some((v) => v.color !== null)
  const withStock = detail.stock_date !== null
  const withMargin = variants.some((v) => v.margin)
  if (!withSize && !withColor) {
    return <p>{t('Sus ventas no traen talla ni color. Indica sus columnas en el perfil al importar.')}</p>
  }
  return (
    <>
      {detail.stock_date !== null && (
        <p className="muted small">
          {detail.stock === null
            ? t('Sus códigos no están en la foto de existencias del {date}.', { date: formatDate(detail.stock_date) })
            : t('Había {quantity} unidades del modelo el {date}, el día de la última foto de existencias.',
                { quantity: formatQuantity(detail.stock), date: formatDate(detail.stock_date) })}
        </p>
      )}
      <div className="table-wrap">
        <table className={withMargin ? 'table table-records records-wide' : 'table table-records'}>
          <caption>{t('Tallas y colores de {name}, de más a menos ventas netas', { name: detail.model })}</caption>
          <thead>
            <tr>
              {withSize && <th scope="col">{t('Talla')}</th>}
              {withColor && <th scope="col">{t('Color')}</th>}
              <th scope="col" className="num">{t('Unidades')}</th>
              <th scope="col" className="num">{t('Ventas netas')}</th>
              <th scope="col">{t('Peso')}</th>
              {withStock && <th scope="col" className="num">{t('Existencias')}</th>}
              {withMargin && <MarginHeaders />}
            </tr>
          </thead>
          <tbody>
            {variants.slice(0, shown).map((v) => (
              <tr key={`${v.size_key}|${v.color_key}`}>
                {withSize && <td className="cell-title">{v.size ?? t('Sin talla')}</td>}
                {withColor && (
                  <td className={withSize ? undefined : 'cell-title'} data-label={withSize ? t('Color') : undefined}>
                    {v.color ?? t('Sin color')}
                  </td>
                )}
                <td className="num" data-label={t('Unidades')}>{v.units === null ? '—' : formatQuantity(v.units)}</td>
                <td className="num cell-main" data-unit={currency}>{formatAmount(v.net_sales)}</td>
                <td data-label={t('Peso')}><ShareCell share={v.share_pct} /></td>
                {withStock && (
                  <td className="num" data-label={t('Existencias')}>{v.stock === null ? '—' : formatQuantity(v.stock)}</td>
                )}
                {withMargin && <MarginCells margin={v.margin} currency={currency} />}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {variants.length > shown && (
        <div>
          <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>
            {t('Ver más tallas y colores')}
          </button>
        </div>
      )}
      {withStock && variants.some((v) => v.stock === null) && (
        <p className="muted small">
          {t('— Sin existencias conocidas: su código no está en la foto, o es el mismo para varias tallas o colores.')}
        </p>
      )}
      <Definitions definitions={detail.definitions} />
    </>
  )
}
