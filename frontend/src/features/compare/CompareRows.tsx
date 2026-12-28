/** Lo que se ve al comparar cada fila con otro periodo (D120). Las cifras y los avisos son de la API. */

import type { ComparedFigures, OtherPeriod } from '../../api/types'
import { SegmentedField } from '../../components/SegmentedField'
import { SortHeader } from '../../components/sortable'
import type { Sort } from '../../components/useSort'
import { formatDateRange } from '../../format'
import { CompareDates } from '../panel/CompareDates'
import type { Period } from '../panel/period'
import { Change } from './Change'
import { useRowComparison, type RowComparison } from './useRowComparison'
import { formatAmount } from '../../format'
import { options, t } from '../../i18n'

const CHOICES = options<{ id: RowComparison, label: string }, 'label'>([
  { id: 'none', label: 'Nada' },
  { id: 'previous', label: 'Periodo anterior' },
  { id: 'year', label: 'Mismo periodo del año anterior' },
  { id: 'custom', label: 'Otras fechas' },
], 'label')

/** «Comparar con», para la barra de filtros. «Otras fechas» empieza por las de un año antes. */
export function CompareField({ period }: { period: Period }) {
  const { comparison, other, choose } = useRowComparison()
  return (
    <>
      <SegmentedField label={t('Comparar con')} options={CHOICES} value={comparison}
                      onChange={(next) => choose(next, other ?? { from: yearBefore(period.from), to: yearBefore(period.to) })} />
      {other && <CompareDates key={`${other.from}|${other.to}`} value={other}
                              onApply={(dates) => choose('custom', dates)} />}
    </>
  )
}

function yearBefore(day: string): string {
  const [year, ...rest] = day.split('-')
  const same = rest.join('-')
  return `${String(Number(year) - 1).padStart(4, '0')}-${same === '02-29' ? '02-28' : same}`
}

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
      <th scope="col" className="num">{t('Antes')}</th>
      <SortHeader sort={sort} id="change" className="num">{t('Diferencia')}</SortHeader>
    </>
  )
}

export function ComparedCells({ compared }: { compared: ComparedFigures | null | undefined }) {
  return (
    <>
      <td className="num" data-label={t('Antes')}>{compared ? formatAmount(compared.previous) : '—'}</td>
      <td className="num" data-label={t('Diferencia')}>
        {compared ? <Change change={compared.change} pct={compared.change_pct} /> : '—'}
      </td>
    </>
  )
}
