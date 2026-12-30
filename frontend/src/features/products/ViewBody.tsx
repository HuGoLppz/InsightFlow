/** Lo que rodea a las listas de «Productos»: las fechas, los avisos y un apartado por moneda. */

import type { ReactNode } from 'react'
import type { ComparedFigures, Company, MarginFigures, OtherPeriod } from '../../api/types'
import { formatMoney } from '../../format'
import { t, tn } from '../../i18n'
import { ComparisonNote } from '../compare/CompareRows'
import { Change } from '../compare/Change'
import { Definitions } from '../geography/CountriesPage'
import { PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, type Scope } from '../geography/usePlace'
import { MarginLine } from '../margins/Margin'

export function ViewBody<Block extends { currency: string }>({ company, period, data, busy, missing, children }: {
  company: Company, period: Scope, busy: boolean,
  data: { date_from: string, date_to: string, by_currency: Block[], definitions: Record<string, string>,
          comparison?: OtherPeriod | null },
  /** Por qué no hay lista aunque haya ventas. */
  missing?: ReactNode,
  /** `single`: con una sola moneda, el título que la dice sobra a la vista (D135). */
  children: (block: Block, single: boolean) => ReactNode,
}) {
  const blocks = data.by_currency
  return (
    <div className="stack products-view" aria-busy={busy}>
      <p className="period-summary">
        <PlaceSummary company={company} period={period} place={period} alone />
      </p>
      {!data.comparison?.date_from && <ComparisonNote comparison={data.comparison} />}
      {blocks.length === 0 && <div className="notice">{noSalesMessage(period)}</div>}
      {blocks.length > 0 && missing}
      {!missing && blocks.length > 1 && (
        <div className="notice">
          {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
              'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
              { n: blocks.length })}
        </div>
      )}
      {!missing && blocks.map((block) => children(block, blocks.length === 1))}
      {!missing && data.comparison?.date_from && <ComparisonNote comparison={data.comparison} />}
      {!missing && <Definitions definitions={data.definitions} />}
    </div>
  )
}

/** Cuánto suma la lista de una moneda, cuánto ha cambiado y qué no incluye. */
export function ListTotal({ net, currency, compared, margin, of, without }: {
  net: string, currency: string, compared: ComparedFigures | null | undefined,
  margin: MarginFigures | null | undefined,
  /** «de ventas netas en 22 modelos». */
  of: string, without?: string,
}) {
  return (
    <div className="list-total">
      <p className="list-total-main">
        <strong>{formatMoney(net, currency)}</strong> {of}{' '}
        {compared && <Change change={compared.change} pct={compared.change_pct}
                             text={(value) => formatMoney(value, currency)} />}
        {compared && <span className="muted small"> {t('antes {value}', { value: formatMoney(compared.previous, currency) })}</span>}
      </p>
      {without && <p className="muted small">{without}</p>}
      <MarginLine margin={margin} currency={currency} />
    </div>
  )
}
