/** Cuánto se lleva de cada objetivo: el texto y una barra. Las cifras llegan de la API. */

import type { PlaceProgressItem, TargetProgressItem } from '../../api/types'
import { formatAmount, formatPercent } from '../../format'
import { t, tx } from '../../i18n'

export function TargetProgress({ items }: { items: (TargetProgressItem | PlaceProgressItem)[] }) {
  return (
    <ul className="target-list">
      {items.map((item) => (
        <li key={'key' in item ? `${item.key}|${item.currency}` : item.currency}>
          {'name' in item && <p className="target-name">{item.name}</p>}
          <p>
            {tx('<b>{sold}</b> de {target}', {
              sold: formatAmount(item.net_sales, item.currency), target: formatAmount(item.target, item.currency),
              b: (text) => <strong className="target-sold">{text}</strong>,
            })}
          </p>
          {/* Solo dibuja: la barra se llena al llegar, y lo dice el texto de debajo. */}
          <progress max={100} value={Math.min(Math.max(Number(item.percent), 0), 100)}
                    aria-label={'name' in item
                      ? t('Objetivo de {name} en {currency}', { name: item.name, currency: item.currency })
                      : t('Objetivo en {currency}', { currency: item.currency })} />
          <p className="small">
            {t('{percent} del objetivo.', { percent: formatPercent(item.percent) })}{' '}
            {Number(item.remaining) > 0
              ? t('Faltan {amount}.', { amount: formatAmount(item.remaining, item.currency) })
              : Number(item.excess) > 0
                ? t('Objetivo superado en {amount}.', { amount: formatAmount(item.excess, item.currency) })
                : t('Objetivo alcanzado.')}
          </p>
        </li>
      ))}
    </ul>
  )
}
