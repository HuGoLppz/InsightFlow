/** Lo que se ve al comparar cada fila con otro periodo (D120). Las cifras y los avisos son de la API. */

import type { ComparedFigures, OtherPeriod } from '../../api/types'
import { SortHeader } from '../../components/sortable'
import type { Sort } from '../../components/useSort'
import { formatDateRange } from '../../format'
import { Change } from './Change'
import { formatAmount } from '../../format'
import { t } from '../../i18n'

/** Con qué se compara, o por qué no se puede. */
export function ComparisonNote({ comparison }: { comparison: OtherPeriod | null | undefined }) {
  if (!comparison) return null
  if (!comparison.date_from || !comparison.date_to) {
    return <div className="notice">{t('Sin comparación: {reason}.', { reason: comparison.unavailable_reason ?? '' })}</div>
  }
  return (
    <p className="muted small">
      {t('Comparado con {dates}. Lo que se vendió entonces y ahora no, sale con 0.',
         { dates: formatDateRange(comparison.date_from, comparison.date_to) })}
      {comparison.length_warning && ` ${comparison.length_warning}`}
    </p>
  )
}

/** «12.000,00 € antes, −5,0 %», para el total de un bloque. */
export function ComparedLine({ compared, currency }: { compared: ComparedFigures | null | undefined, currency: string }) {
  if (!compared) return null
  return (
    <p className="compared-line">
      <Change change={compared.change} pct={compared.change_pct} currency={currency} />
      <span className="muted small">{t('antes {value}', { value: formatAmount(compared.previous, currency) })}</span>
    </p>
  )
}

/** Las dos columnas de una tabla. «Diferencia» ordena. */
export function ComparedHeaders<Id extends string>({ sort }: { sort: Sort<Id | 'change'> }) {
  return (
    <>
      <th scope="col" className="num cell-extra">{t('Antes')}</th>
      <SortHeader sort={sort} id="change" className="num">{t('Diferencia')}</SortHeader>
    </>
  )
}

export function ComparedCells({ compared }: { compared: ComparedFigures | null | undefined }) {
  return (
    <>
      <td className="num cell-extra" data-label={t('Antes')}>{compared ? formatAmount(compared.previous) : '—'}</td>
      <td className="num" data-label={t('Diferencia')}>
        {compared ? <Change change={compared.change} pct={compared.change_pct} /> : '—'}
      </td>
    </>
  )
}
