/**
 * El objetivo del mes en curso, en el panel (D89): el mes del último día con ventas, no el de
 * hoy. Debajo, los de cada tienda y vendedor (D122). Sin ninguno para ese mes no sale nada.
 */

import { useState } from 'react'
import { formatDate } from '../../format'
import type { Company, PlaceProgressItem } from '../../api/types'
import { monthName } from './months'
import { TargetProgress } from './TargetProgress'
import { useTargetProgress } from './useTargetProgress'
import './Targets.css'
import { t } from '../../i18n'

export function TargetCard({ company }: { company: Company }) {
  const { data } = useTargetProgress(company)
  if (!data?.month || data.items.length + data.places.length === 0) return null
  const stores = data.places.filter(({ scope }) => scope === 'store')
  const sellers = data.places.filter(({ scope }) => scope === 'seller')

  return (
    <section className="card target-card" aria-labelledby="target-title">
      <h2 id="target-title" className="card-title">{t('Objetivo de {month}', { month: monthName(data.month) })}</h2>
      {data.items.length > 0 && <TargetProgress items={data.items} />}
      {data.places.length > 0 && (
        <details className="target-places-all" open={data.items.length === 0}>
          <summary>{t('Ver cada tienda y cada vendedor')}</summary>
          <Places title={t('Por tienda')} items={stores} />
          <Places title={t('Por vendedor')} items={sellers} />
        </details>
      )}
      <p className="muted small">
        {data.last_day
          ? t('Ventas netas del mes hasta el último día con datos ({date}). No cambian con las fechas ni los filtros de esta pantalla.',
              { date: formatDate(data.last_day) })
          : t('Ventas netas del mes hasta el último día con datos. No cambian con las fechas ni los filtros de esta pantalla.')}
      </p>
    </section>
  )
}

const SHOWN = 6

/** Las tiendas o los vendedores con objetivo, en el orden de la API: primero a quien más le falta. */
function Places({ title, items }: { title: string, items: PlaceProgressItem[] }) {
  const [all, setAll] = useState(false)
  if (items.length === 0) return null
  return (
    <section aria-label={title}>
      <h3 className="target-subtitle">{title}</h3>
      <TargetProgress items={all ? items : items.slice(0, SHOWN)} />
      {!all && items.length > SHOWN && (
        <button type="button" className="btn btn-secondary" onClick={() => setAll(true)}>
          {t('Ver los {n}', { n: items.length })}
        </button>
      )}
    </section>
  )
}
