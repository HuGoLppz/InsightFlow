/**
 * Coste y margen (D79). Las cifras y la regla del 50 % son de la API. Si la empresa no tiene
 * ningún coste, la API no manda nada y nada de esto se pinta.
 */

import { useId } from 'react'
import type { MarginFigures } from '../../api/types'
import { SortHeader } from '../../components/sortable'
import type { Sort } from '../../components/useSort'
import { asSentence, formatAmount, formatPercent } from '../../format'
import './Margin.css'
import { t } from '../../i18n'

const howToAdd = () => t('Para añadir el coste, revierte la carga y vuelve a importar el archivo indicando su columna.')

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
        margin: formatAmount(margin.margin!, currency), percent: percent(margin.margin_pct),
        cost: formatAmount(margin.cost!, currency), coverage: percent(margin.coverage_pct),
      })}
    </p>
  )
}

/** La tarjeta del panel, con las cifras del periodo con el que se compara, si las hay. */
export function MarginCard({ currency, current, previous, definition }: {
  currency: string, current: MarginFigures, previous: MarginFigures | null, definition: string | undefined,
}) {
  const id = useId()
  const before = previous?.available ? previous : null
  const figures = [
    { label: t('Coste'), value: amount(current.cost, currency), was: before && amount(before.cost, currency) },
    { label: t('Margen'), value: amount(current.margin, currency), was: before && amount(before.margin, currency) },
    { label: t('Margen (%)'), value: percent(current.margin_pct), was: before && percent(before.margin_pct) },
  ]

  return (
    <div role="group" aria-labelledby={id} className="card margin-card">
      <h3 id={id}>{t('Margen en {currency}', { currency })}</h3>
      {current.available
        ? (
          <>
            <dl className="margin-figures">
              {figures.map((f) => (
                <div key={f.label}>
                  <dt>{f.label}</dt>
                  <dd className="num">{f.value}</dd>
                  {f.was && <dd className="muted small">{t('antes {value}', { value: f.was })}</dd>}
                </div>
              ))}
            </dl>
            <p className="muted small">
              {t('El {percent} de las ventas tiene coste.', { percent: percent(current.coverage_pct) })}
              {before && ` ${t('En el otro periodo, el {percent}.', { percent: percent(before.coverage_pct) })}`}
            </p>
          </>
        )
        : <p className="muted">{t('No se puede calcular.')} {asSentence(current.reason ?? '')} {howToAdd()}</p>}
      {definition && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          <p>{definition}</p>
        </details>
      )}
    </div>
  )
}

/** Las tres columnas de una tabla. Con `sort`, «Margen» ordena. */
export function MarginHeaders<Id extends string>({ sort }: { sort?: Sort<Id | 'margin'> }) {
  return (
    <>
      <th scope="col" className="num">{t('Coste')}</th>
      {sort
        ? <SortHeader sort={sort} id="margin" className="num">{t('Margen')}</SortHeader>
        : <th scope="col" className="num">{t('Margen')}</th>}
      <th scope="col" className="num">{t('Margen (%)')}</th>
    </>
  )
}

export function MarginCells({ margin, currency }: { margin: MarginFigures | null | undefined, currency: string }) {
  const coverage = margin?.coverage_pct
  return (
    <>
      <td className="num" data-label={t('Coste')} title={margin?.reason ?? undefined}>{amount(margin?.cost ?? null)}</td>
      <td className="num" data-label={t('Margen')}>
        <span aria-label={margin?.margin ? formatAmount(margin.margin, currency) : undefined}>
          {amount(margin?.margin ?? null)}
        </span>
        {coverage != null && <small className="margin-coverage">{t('{percent} con coste', { percent: percent(coverage) })}</small>}
      </td>
      <td className="num" data-label={t('Margen (%)')}>{percent(margin?.margin_pct ?? null)}</td>
    </>
  )
}
