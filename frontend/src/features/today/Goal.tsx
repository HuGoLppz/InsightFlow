/**
 * El objetivo de la empresa y si el mes va por delante o por detrás (D89 y D127). Es el del mes
 * que se mira o, con otro periodo, el del mes en curso; nunca depende de los filtros.
 */

import { Link } from 'react-router'
import type { Company, CompanyProgressItem } from '../../api/types'
import { formatAmount, formatDate, formatMoney, formatPercent } from '../../format'
import { t, tx } from '../../i18n'
import { canManageCompany } from '../../permissions'
import { usePlace } from '../geography/usePlace'
import { bucketEnd } from '../panel/period'
import { monthName } from '../targets/months'
import { useGoal, type Coverage } from './useToday'

export function Goal({ company, coverage }: { company: Company, coverage: Coverage }) {
  const { goal: { data }, own } = useGoal(company, coverage)
  const [place] = usePlace()
  if (!data?.month) return null
  if (data.items.length === 0) {
    // En un mes ya pasado no hay nada que ponerse.
    return canManageCompany(company) && !company.is_example && data.month.slice(0, 7) >= coverage.last.slice(0, 7) && (
      <p className="goal goal-none">
        {tx('No hay objetivo para {month}. <a>Ponte uno</a> y aquí verás si vas bien.', {
          month: monthName(data.month), a: (text) => <Link to={`/empresas/${company.id}/ajustes/objetivos`}>{text}</Link>,
        })}
      </p>
    )
  }
  const over = data.last_day !== null && data.last_day >= bucketEnd(data.month, 'month')
  const month = monthName(data.month)
  return (
    <section className="goal" aria-label={t('Objetivo de {month}', { month })}>
      {data.items.map((item) => (
        <GoalItem key={item.currency} item={item} over={over} own={own} month={month} lastDay={data.last_day} />
      ))}
      {(!own || Object.values(place).some(Boolean)) && (
        <p>{t('Es el objetivo de {month}, de toda la empresa.', { month })}</p>
      )}
    </section>
  )
}

/** Una línea que dice cómo va; el mes acabado ya no va por delante ni por detrás. */
function title({ excess, remaining, pace, currency }: CompanyProgressItem, over: boolean): string {
  const money = (value: string) => formatMoney(value.replace('-', ''), currency)
  if (Number(excess) > 0) return t('Objetivo superado en {amount}', { amount: money(excess) })
  if (Number(remaining) === 0) return t('Objetivo alcanzado')
  if (over || !pace) return t('Faltan {amount} para el objetivo', { amount: money(remaining) })
  const ahead = Math.round(Number(pace.difference))
  if (ahead === 0) return t('Justo al ritmo del objetivo')
  return ahead > 0 ? t('{amount} por delante del objetivo', { amount: money(pace.difference) })
    : t('{amount} por detrás del objetivo', { amount: money(pace.difference) })
}

const monthTitle = (month: string) => month.charAt(0).toLocaleUpperCase() + month.slice(1)
const lower = (text: string) => text.charAt(0).toLocaleLowerCase() + text.slice(1)

// Solo dibuja: lo que pasa del objetivo llena la barra, y lo dice el texto.
const drawn = (percent: string) => Math.min(Math.max(Number(percent), 0), 100)

function GoalItem({ item, over, own, month, lastDay }: {
  item: CompanyProgressItem, over: boolean, month: string, lastDay: string | null,
  /** El mes del objetivo es el que se mira arriba. */
  own: boolean,
}) {
  const { currency } = item
  const pace = over || Number(item.remaining) === 0 ? null : item.pace
  const byDays = pace?.method === 'days'
  return (
    <div className="goal-item">
      <p className="goal-title">{own ? title(item, over) : `${monthTitle(month)}: ${lower(title(item, over))}`}</p>
      <div className="goal-track" role="progressbar" aria-valuemin={0} aria-valuemax={100}
           aria-valuenow={drawn(item.percent)} aria-label={t('Objetivo en {currency}', { currency })}>
        <span className="goal-done" style={{ width: `${drawn(item.percent)}%` }} />
        {pace && <span className="goal-mark" style={{ left: `${drawn(pace.share_pct)}%` }} />}
      </div>
      <p className="goal-ends">
        <span>{over ? t('Llegó al {percent}', { percent: formatPercent(item.percent) })
          : t('Llevas el {percent}', { percent: formatPercent(item.percent) })}</span>
        <span>{formatMoney(item.target, currency)}</span>
      </p>
      <details className="goal-how">
        <summary>{byDays ? t('Repartido por días: cómo se calcula') : t('¿Cómo se calcula?')}</summary>
        <p>
          {t('{sold} de {target}, con las ventas netas de {month} hasta el {date}.', {
            sold: formatAmount(item.net_sales, currency), target: formatAmount(item.target, currency),
            month, date: lastDay ? formatDate(lastDay) : '—',
          })}
          {pace && <>{' '}{byDays
            ? tx('Ese mes del año anterior no tiene todas sus ventas, así que el objetivo se reparte por igual entre los días: ya tocaría llevar el {percent}, <b>{amount}</b>. Es la marca blanca de la barra.', {
              percent: formatPercent(pace.share_pct), amount: formatMoney(pace.expected, currency),
              b: (text) => <strong>{text}</strong> })
            : tx('El año anterior, a estas alturas se había vendido el {percent} del mes: ya tocaría llevar <b>{amount}</b>. Es la marca blanca de la barra.', {
              percent: formatPercent(pace.share_pct), amount: formatMoney(pace.expected, currency),
              b: (text) => <strong>{text}</strong> })}</>}
        </p>
      </details>
    </div>
  )
}
