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

const HOW_TO_ADD = 'Para añadir el coste, revierte la carga y vuelve a importar el archivo indicando su columna.'

const amount = (value: string | null, currency?: string) => (value === null ? '—' : formatAmount(value, currency))
const percent = (value: string | null) => (value === null ? '—' : formatPercent(value))

/** «52,00 EUR de margen (47,3 %) · el 68,7 % de las ventas tiene coste», para un total. */
export function MarginLine({ margin, currency }: { margin: MarginFigures | null | undefined, currency: string }) {
  if (!margin) return null
  if (!margin.available) return <p className="muted small">Sin margen: {margin.reason}. {HOW_TO_ADD}</p>
  return (
    <p className="muted small">
      Margen: {formatAmount(margin.margin!, currency)} ({percent(margin.margin_pct)}), con un coste
      de {formatAmount(margin.cost!, currency)}. El {percent(margin.coverage_pct)} de las ventas tiene coste.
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
    { label: 'Coste', value: amount(current.cost, currency), was: before && amount(before.cost, currency) },
    { label: 'Margen', value: amount(current.margin, currency), was: before && amount(before.margin, currency) },
    { label: 'Margen (%)', value: percent(current.margin_pct), was: before && percent(before.margin_pct) },
  ]

  return (
    <div role="group" aria-labelledby={id} className="card margin-card">
      <h3 id={id}>Margen en {currency}</h3>
      {current.available
        ? (
          <>
            <dl className="margin-figures">
              {figures.map((f) => (
                <div key={f.label}>
                  <dt>{f.label}</dt>
                  <dd className="num">{f.value}</dd>
                  {f.was && <dd className="muted small">antes {f.was}</dd>}
                </div>
              ))}
            </dl>
            <p className="muted small">
              El {percent(current.coverage_pct)} de las ventas tiene coste.
              {before && ` En el otro periodo, el ${percent(before.coverage_pct)}.`}
            </p>
          </>
        )
        : <p className="muted">No se puede calcular. {asSentence(current.reason ?? '')} {HOW_TO_ADD}</p>}
      {definition && (
        <details className="kpi-definition">
          <summary>¿Cómo se calcula?</summary>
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
      <th scope="col" className="num">Coste</th>
      {sort
        ? <SortHeader sort={sort} id="margin" className="num">Margen</SortHeader>
        : <th scope="col" className="num">Margen</th>}
      <th scope="col" className="num">Margen (%)</th>
    </>
  )
}

export function MarginCells({ margin, currency }: { margin: MarginFigures | null | undefined, currency: string }) {
  const coverage = margin?.coverage_pct
  return (
    <>
      <td className="num" data-label="Coste" title={margin?.reason ?? undefined}>{amount(margin?.cost ?? null)}</td>
      <td className="num" data-label="Margen">
        <span aria-label={margin?.margin ? formatAmount(margin.margin, currency) : undefined}>
          {amount(margin?.margin ?? null)}
        </span>
        {coverage != null && <small className="margin-coverage">{percent(coverage)} con coste</small>}
      </td>
      <td className="num" data-label="Margen (%)">{percent(margin?.margin_pct ?? null)}</td>
    </>
  )
}
