/**
 * Coste y margen (D79). Las cifras y la regla del 50 % son de la API. Si la empresa no tiene
 * ningún coste, la API no manda nada y nada de esto se pinta.
 */

import { useId } from 'react'
import type { MarginFigures } from '../../api/types'
import { SortHeader } from '../../components/sortable'
import type { Sort } from '../../components/useSort'
import { asSentence, formatAmount, formatMoney, formatPercent } from '../../format'
import './Margin.css'
import { t } from '../../i18n'

const howToAdd = () => t('Seguramente el archivo de alguna tienda no trae el coste. Si puedes sacarlo con esa columna, revierte solo su carga e impórtalo otra vez.')

const amount = (value: string | null, currency?: string) => (value === null ? '—' : formatAmount(value, currency))
const percent = (value: string | null) => (value === null ? '—' : formatPercent(value))

/** «52,00 EUR de margen (47,3 %) · el 68,7 % de las ventas tiene coste», para un total. */
export function MarginLine({ margin, currency }: { margin: MarginFigures | null | undefined, currency: string }) {
  if (!margin) return null
  if (!margin.available) {
    return <p className="muted small">{t('Sin margen: {reason}.', { reason: margin.reason ?? '' })} {howToAdd()}</p>
  }
  return (
    <p className="muted small">
      {t('Margen: {margin} ({percent}), con un coste de {cost}. El {coverage} de las ventas tiene coste.', {
        margin: formatMoney(margin.margin!, currency), percent: percent(margin.margin_pct),
        cost: formatMoney(margin.cost!, currency), coverage: percent(margin.coverage_pct),
      })}
    </p>
  )
}

/** El margen entre las cifras del periodo: el porcentaje en grande y, debajo, de dónde sale. */
export function MarginCard({ currency, current, previous, definition }: {
  currency: string, current: MarginFigures, previous: MarginFigures | null, definition: string | undefined,
}) {
  const id = useId()
  const before = previous?.available ? previous : null
  return (
    <div role="group" aria-labelledby={id} className="kpi">
      <span id={id} className="kpi-label">{t('Margen en {currency}', { currency })}</span>
      <p className={`kpi-value ${current.available ? '' : 'kpi-value-missing'}`}>
        {current.available ? <span className="kpi-number">{percent(current.margin_pct)}</span> : t('No disponible')}
      </p>
      <div className="kpi-detail">
        {current.available
          ? (
            <>
              <p className="kpi-reason">
                {t('{margin}, con un coste de {cost}.', {
                  margin: formatAmount(current.margin!, currency), cost: formatAmount(current.cost!, currency) })}
                {before && ` ${t('Antes, {percent}.', { percent: percent(before.margin_pct) })}`}
              </p>
              <p className="kpi-reason">
                {t('El {percent} de las ventas tiene coste.', { percent: percent(current.coverage_pct) })}
              </p>
            </>
          )
          : <p className="kpi-reason">{asSentence(current.reason ?? '')}. {howToAdd()}</p>}
      </div>
      {definition && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          <p>{definition}</p>
          {before && (
            <p>
              {t('En el otro periodo: {margin} de margen, con un coste de {cost}, y el {percent} de las ventas con coste.', {
                margin: formatAmount(before.margin!, currency), cost: formatAmount(before.cost!, currency),
                percent: percent(before.coverage_pct) })}
            </p>
          )}
        </details>
      )}
    </div>
  )
}

/** Las tres columnas de una tabla. Con `sort`, «Margen» ordena. */
export function MarginHeaders<Id extends string>({ sort }: { sort?: Sort<Id | 'margin'> }) {
  return (
    <>
      <th scope="col" className="num cell-extra">{t('Coste')}</th>
      {sort
        ? <SortHeader sort={sort} id="margin" className="num cell-earned">{t('Margen')}</SortHeader>
        : <th scope="col" className="num cell-earned">{t('Margen')}</th>}
      <th scope="col" className="num">{t('Margen (%)')}</th>
    </>
  )
}

export function MarginCells({ margin, currency }: { margin: MarginFigures | null | undefined, currency: string }) {
  const coverage = margin?.coverage_pct
  return (
    <>
      <td className="num cell-extra" data-label={t('Coste')} title={margin?.reason ?? undefined}>{amount(margin?.cost ?? null)}</td>
      <td className="num cell-earned" data-label={t('Margen')}>
        <span aria-label={margin?.margin ? formatAmount(margin.margin, currency) : undefined}>
          {amount(margin?.margin ?? null)}
        </span>
        {coverage != null && <small className="margin-coverage">{t('{percent} con coste', { percent: percent(coverage) })}</small>}
      </td>
      <td className="num cell-margin" data-label={t('Margen (%)')}>{percent(margin?.margin_pct ?? null)}</td>
    </>
  )
}
