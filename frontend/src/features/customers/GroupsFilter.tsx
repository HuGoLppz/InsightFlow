/**
 * Los grupos de clientes (D31), con el nombre que describe lo que se ve en cada uno (D128), para
 * filtrar la lista. De dónde salen se explica aparte, en «¿Cómo se calculan los grupos?».
 */

import type { Segments } from '../../api/types'
import { formatAmount, formatPercent, formatQuantity } from '../../format'
import { t, tn } from '../../i18n'
import { Figures } from '../products/PickedLayout'
import { ago } from './days'

export function GroupsFilter({ data, currency, chosen, onChoose }: {
  data: Segments, currency: string, chosen: number | null, onChoose: (group: number | null) => void,
}) {
  if (!data.available || !data.overall) {
    return <div className="notice">{t('No hay grupos: {reason}.', { reason: data.reason ?? '' })}</div>
  }
  const { overall } = data
  const group = data.groups.find((one) => one.number === chosen)
  const count = (n: number) => tn('{n} cliente', '{n} clientes', { n })
  return (
    <>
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
