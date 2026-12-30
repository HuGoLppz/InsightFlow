/**
 * Ventas por modelo y, al lado, el elegido: su evolución, sus tallas y colores con sus existencias
 * y con qué se compra (D124, D132). El modelo sale de una columna del archivo: nunca del nombre.
 */

import { useId, useState } from 'react'
import type { CompareQuery } from '../../api/client'
import type { Company, CurrencyModels, ModelSales, Models } from '../../api/types'
import { ExportButtons } from '../../components/ExportButtons'
import { SortHeader, SortSelect } from '../../components/sortable'
import { sortRows, useSort, type SortOption } from '../../components/useSort'
import { useScreen } from '../../components/useScreen'
import { currencySign, formatAmount, formatInteger, formatQuantity } from '../../format'
import { options, t, tn } from '../../i18n'
import { ComparedCells, ComparedHeaders } from '../compare/CompareRows'
import { CHANGE_SORT } from '../compare/sort'
import { ShareCell } from '../geography/ShareCell'
import { largest } from '../geography/shares'
import type { Scope } from '../geography/usePlace'
import { MarginCells, MarginHeaders } from '../margins/Margin'
import { MARGIN_SORT } from '../margins/sort'
import type { Granularity } from '../panel/period'
import { ModelPanel } from './ModelPanel'
import { usePicked } from './picked'
import { ListAndDetail, PickLink } from './PickedLayout'
import { ListTotal, ViewBody } from './ViewBody'

const SHOWN = 25

const label = (model: ModelSales) => model.model ?? t('Sin modelo')

type Props = {
  company: Company, period: Scope, compare: CompareQuery, granularity: Granularity,
  onGranularity: (g: Granularity) => void,
}

export function ModelsView({ models, busy, ...props }: Props & { models: Models, busy: boolean }) {
  const anyModel = models.by_currency.some((block) => block.models.some((m) => m.model !== null))
  return (
    <ViewBody company={props.company} period={props.period} data={models} busy={busy} missing={!anyModel && (
      <div className="notice">
        {t('Las ventas de este periodo no traen modelo. Si el archivo de origen tiene una columna con el modelo, y otras con la talla o el color, indícalas en el perfil al importar; para las cargas ya hechas, revierte la carga y vuelve a importar el archivo.')}
      </div>
    )}>
      {(block, single) => <CurrencyBlock key={block.currency} {...props} block={block} single={single} />}
    </ViewBody>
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

function CurrencyBlock({ block, single, ...props }: Props & { block: CurrencyModels, single: boolean }) {
  const { company, period, compare } = props
  const { currency } = block
  const { of, to } = usePicked()
  const [shown, setShown] = useState(SHOWN)
  const withMargin = Boolean(block.margin)
  const withCompared = Boolean(block.compared)
  const sort = useSort<ModelOrder>('orden', [
    ...MODEL_ORDERS, ...(withMargin ? [MARGIN_SORT] : []), ...(withCompared ? [CHANGE_SORT] : [])], 'net_sales')
  const sorted = sortRows(block.models, sort, {
    name: (m) => m.model, products: (m) => m.products, units: (m) => m.units, net_sales: (m) => m.net_sales,
    share: (m) => m.share_pct, margin: (m) => m.margin?.margin ?? null, change: (m) => m.compared?.change ?? null,
  })
  const named = sorted.filter((m) => m.model !== null)
  const most = largest(block.models)
  const picked = of('modelo', currency)
  const first = named[0]
  // Sin sitio al lado, no hay ninguna elegida hasta que se entra en ella.
  const beside = useScreen() === 'desktop'
  const selected = picked ?? (beside && first ? { key: first.key, name: first.model } : undefined)
  const selectedName = block.models.find((m) => m.key === selected?.key)?.model ?? selected?.name ?? selected?.key
  const headingId = useId()

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h2 id={headingId} className={single ? 'visually-hidden' : undefined}>{t('Modelos en {currency}', { currency })}</h2>
      <ListTotal net={block.net_sales} currency={currency} compared={block.compared} margin={block.margin}
                 of={tn('de ventas netas en {n} modelo.', 'de ventas netas en {n} modelos.', { n: named.length })}
                 without={t('No incluyen los descuentos ({discounts}), que no son de ningún producto.',
                            { discounts: formatAmount(block.discounts, currency) })} />
      <ListAndDetail
        detail={selected && (
          <ModelPanel {...props} currency={currency} model={selected.key} name={selectedName ?? selected.key} />
        )}
        list={(
          <>
            <div className="table-wrap">
              <SortSelect sort={sort} what={t('modelos en {currency}', { currency })} />
              <table className={`table table-records only-main ${withMargin || withCompared ? 'records-wide' : ''}`} data-order={sort.order}>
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
                    <tr key={m.key} className={m.key === selected?.key ? 'row-selected' : undefined}>
                      <td className="cell-title">
                        {m.model === null ? label(m) : (
                          <PickLink to={to('modelo', m.key, m.model, currency)} current={m.key === selected?.key}>{label(m)}</PickLink>
                        )}
                      </td>
                      <td className="num cell-count" data-label={t('Productos')}>{formatInteger(m.products)}</td>
                      <td className="num" data-label={t('Unidades')}>{m.units === null ? '—' : formatQuantity(m.units)}</td>
                      <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(m.net_sales)}</td>
                      <td data-label={t('Peso')}><ShareCell share={m.share_pct} most={most} /></td>
                      {withCompared && <ComparedCells compared={m.compared} />}
                      {withMargin && <MarginCells margin={m.margin} currency={currency} />}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {sorted.length > shown && (
              <div>
                <button type="button" className="btn btn-secondary" onClick={() => setShown(shown + SHOWN)}>
                  {t('Ver más modelos')}
                </button>
              </div>
            )}
            <ExportButtons company={company} table="models" what={t('modelos en {currency}', { currency })}
                           scope={period} currency={currency} query={compare} />
          </>
        )} />
    </section>
  )
}
