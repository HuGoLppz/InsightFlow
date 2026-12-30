/**
 * Los grupos de clientes (D31), con el nombre que describe lo que se ve en cada uno (D128), para
 * filtrar la lista. De dónde salen se explica aparte, en «¿Cómo se calculan los grupos?».
 */

import { Link } from 'react-router'
import type { Segments } from '../../api/types'
import { formatAmount, formatPercent, formatPeriod, formatQuantity } from '../../format'
import { t, tn, tx } from '../../i18n'
import { daysIn, type Period } from '../panel/period'
import { Figures } from '../products/PickedLayout'
import { ago } from './days'

/** Con menos, casi todos han comprado una vez y los grupos dicen poco. */
const FEW_DAYS = 90

export function GroupsFilter({ data, currency, period, longer, chosen, onChoose }: {
  data: Segments, currency: string, period: Period, longer: string,
  chosen: number | null, onChoose: (group: number | null) => void,
}) {
  if (!data.available || !data.overall) {
    return <div className="notice">{t('No hay grupos: {reason}.', { reason: data.reason ?? '' })}</div>
  }
  const { overall } = data
  const group = data.groups.find((one) => one.number === chosen)
  const count = (n: number) => tn('{n} cliente', '{n} clientes', { n })
  return (
    <>
      <p className="muted groups-basis">
        {t('Grupos según lo que compró cada uno en {period}.', { period: formatPeriod(period) })}
        {daysIn(period) < FEW_DAYS && <>{' '}
          {tx('Es poco tiempo para distinguir a los clientes: <a>ver los últimos 12 meses</a>.', { a: (text) => <Link to={longer}>{text}</Link> })}</>}
      </p>
      <div className="groups" role="group" aria-label={t('Grupo')}>
        <button type="button" className="group-choice" aria-pressed={!group} onClick={() => onChoose(null)}>
          <strong>{t('Todos')}</strong>
          <span>{count(overall.customers)}</span>
        </button>
        {/* De más a menos valor: los que más importan, delante. */}
        {[...data.groups].reverse().map((one) => (
          <button key={one.number} type="button" className="group-choice" aria-pressed={one === group}
                  onClick={() => onChoose(one === group ? null : one.number)}>
            <strong>{one.name}</strong>
            <span>{count(one.customers)}</span>
            <span>{t('{percent} de las ventas netas', { percent: formatPercent(one.net_sales_share) })}</span>
          </button>
        ))}
      </div>
      {group && (
        <section className="group-usual" aria-label={group.name}>
          <h3>{t('Lo habitual en este grupo')}</h3>
          <Figures figures={[
            { label: t('Última compra'), value: ago(group.recency.median),
              note: t('En todos, {value}', { value: ago(overall.recency.median) }) },
            { label: t('Pedidos'), value: formatQuantity(group.frequency.median),
              note: t('En todos, {value}', { value: formatQuantity(overall.frequency.median) }) },
            { label: t('Ventas netas por cliente'), value: formatAmount(group.monetary.median, currency),
              note: t('En todos, {value}', { value: formatAmount(overall.monetary.median, currency) }) },
            { label: t('Parte de los clientes'), value: formatPercent(group.share),
              note: count(group.customers) },
          ]} />
        </section>
      )}
    </>
  )
}
