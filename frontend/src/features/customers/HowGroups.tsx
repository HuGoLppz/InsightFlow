/**
 * De dónde salen los grupos, plegado: la calidad del reparto (D31), sus límites y las puntuaciones
 * de las que parten (D28). Los textos y las cifras son de la API.
 */

import type { CurrencyRfm, ScoreGroup, Segments } from '../../api/types'
import { formatAmount, formatInteger, formatQuantity, formatScore } from '../../format'
import { t } from '../../i18n'
import { days } from './days'

export function HowGroups({ block, segments }: { block: CurrencyRfm, segments: Segments | undefined }) {
  return (
    <details className="how-groups">
      <summary>{t('¿Cómo se calculan los grupos?')}</summary>
      {segments?.available && (
        <>
          <p>{t('Se junta a los clientes que se parecen en tres cosas: cuánto hace que compraron, cuántos pedidos han hecho y cuánto han gastado. El nombre dice en qué se distingue cada grupo de los demás.')}</p>
          <details className="how-technical">
          <summary>{t('Datos técnicos')}</summary>
          <p>
            {t('{customers} clientes en {groups} grupos de K-Means, numerados de menor a mayor valor.',
               { customers: formatInteger(segments.customers ?? 0), groups: segments.k ?? 0 })}{' '}
            {t('Silueta {silhouette} · estabilidad {stability}.',
               { silhouette: formatScore(segments.silhouette ?? 0), stability: formatScore(segments.stability ?? 0) })}
          </p>
          <ul className="group-quality">
            {segments.groups.map((group) => (
              <li key={group.number}>
                {t('{number}. {name}: silueta {silhouette}', { number: group.number, name: group.name,
                   silhouette: group.silhouette === null ? '—' : formatScore(group.silhouette) })}
              </li>
            ))}
          </ul>
          <dl className="limitations">
            {segments.limitations.map((item) => (
              <div key={item.title} className="limitation">
                <dt>{item.title}</dt>
                <dd>{item.text}</dd>
              </div>
            ))}
          </dl>
          <ScoreTable block={block} />
          </details>
        </>
      )}
      {!segments?.available && <ScoreTable block={block} />}
    </details>
  )
}

/** «12 – 30 días»; si el rango es un solo valor, «3 pedidos» o «1 pedido». */
function range(group: ScoreGroup, unit: 'days' | 'orders'): string {
  const [min, max] = [String(group.min), String(group.max)]
  if (min === max) {
    if (unit === 'days') return days(min)
    const vars = { orders: formatQuantity(min) }
    return Number(min) === 1 ? t('{orders} pedido', vars) : t('{orders} pedidos', vars)
  }
  const vars = { min: formatQuantity(min), max: formatQuantity(max) }
  return unit === 'days' ? t('{min} – {max} días', vars) : t('{min} – {max} pedidos', vars)
}

function ScoreTable({ block }: { block: CurrencyRfm }) {
  const byScore = (groups: ScoreGroup[], score: number) => groups.find((g) => g.score === score)
  // Una puntuación sin clientes no tiene rango: la API da min y max vacíos.
  const cell = (group: ScoreGroup | undefined, range: (g: ScoreGroup) => string) => {
    if (!group) return '—'
    if (group.min === null || group.max === null) return formatInteger(group.customers)
    return <>{formatInteger(group.customers)} <span className="muted small">· {range(group)}</span></>
  }
  return (
    <div className="table-wrap">
      <table className="table table-records">
        <caption>{t('Puntuaciones R, F y M: clientes en cada una y su rango (5 es lo mejor)')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('Puntuación')}</th>
            <th scope="col">{t('Recencia (última compra)')}</th>
            <th scope="col">{t('Frecuencia (pedidos)')}</th>
            <th scope="col">{t('Valor (ventas netas)')}</th>
          </tr>
        </thead>
        <tbody>
          {[5, 4, 3, 2, 1].map((score) => (
            <tr key={score}>
              <th scope="row" className="cell-title" data-label={t('Puntuación')}>{score}</th>
              <td data-label={t('Recencia')}>{cell(byScore(block.recency, score), (g) => range(g, 'days'))}</td>
              <td data-label={t('Frecuencia')}>{cell(byScore(block.frequency, score), (g) => range(g, 'orders'))}</td>
              <td data-label={t('Valor')}>
                {cell(byScore(block.monetary, score),
                      (g) => `${formatAmount(String(g.min))} – ${formatAmount(String(g.max))} ${block.currency}`)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
