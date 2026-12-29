/** Cómo va el objetivo de cada tienda y vendedor (D122), en el orden de la API: primero a quien más le falta. */

import { useId, useState } from 'react'
import type { Company, PlaceProgressItem } from '../../api/types'
import { formatDate, formatMoney, formatPercent } from '../../format'
import { t } from '../../i18n'
import { monthName } from '../targets/months'
import { useGoal, type Coverage } from './useToday'

export function PlaceTargets({ company, coverage }: { company: Company, coverage: Coverage }) {
  const id = useId()
  const { goal: { data } } = useGoal(company, coverage)
  if (!data?.month || data.places.length === 0) return null
  return (
    <section aria-labelledby={id} className="today-part">
      <h2 id={id}>{t('Objetivos de {month}, por tienda y vendedor', { month: monthName(data.month) })}</h2>
      <p className="today-sub">
        {data.last_day
          ? t('Ventas netas del mes hasta el {date}. No cambian con las fechas ni los filtros de esta pantalla.', { date: formatDate(data.last_day) })
          : t('Ventas netas del mes hasta el último día con datos. No cambian con las fechas ni los filtros de esta pantalla.')}
      </p>
      <div className="place-targets">
        <Places title={t('Por tienda')} items={data.places.filter(({ scope }) => scope === 'store')} />
        <Places title={t('Por vendedor')} items={data.places.filter(({ scope }) => scope === 'seller')} />
      </div>
    </section>
  )
}

const SHOWN = 6

function Places({ title, items }: { title: string, items: PlaceProgressItem[] }) {
  const [all, setAll] = useState(false)
  if (items.length === 0) return null
  return (
    <section aria-label={title}>
      <h3>{title}</h3>
      <ul>
        {(all ? items : items.slice(0, SHOWN)).map((item) => {
          // Solo dibuja: la barra se llena al llegar, y lo dice el texto.
          const done = Math.min(Math.max(Number(item.percent), 0), 100)
          return (
            <li key={`${item.key}|${item.currency}`}>
              <span className="place-name">{item.name}</span>
              <span className="place-percent">{formatPercent(item.percent)}</span>
              <div className="place-track" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={done}
                   aria-label={t('Objetivo de {name} en {currency}', { name: item.name, currency: item.currency })}>
                <span style={{ width: `${done}%` }} />
              </div>
              <span className="place-amounts">
                {t('{sold} de {target}', { sold: formatMoney(item.net_sales, item.currency), target: formatMoney(item.target, item.currency) })}
              </span>
            </li>
          )
        })}
      </ul>
      {!all && items.length > SHOWN && (
        <button type="button" className="btn btn-secondary" onClick={() => setAll(true)}>
          {t('Ver los {n}', { n: items.length })}
        </button>
      )}
    </section>
  )
}
