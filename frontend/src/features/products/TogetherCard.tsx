/**
 * Con qué productos o modelos se vende el elegido en el mismo pedido (IMPROVEMENTS.md, mejora 10;
 * D84 y D132). No dice que uno haga comprar el otro. Las cifras llegan de la API.
 */

import { useQuery } from '@tanstack/react-query'
import { useId } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, ProductsTogether } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatInteger, formatPercent, formatQuantity } from '../../format'
import type { Scope } from '../geography/usePlace'
import { t, tn } from '../../i18n'
import { usePicked } from './picked'

type Kind = 'producto' | 'modelo'

export function TogetherCard({ company, period, currency, kind, id, name }: {
  company: Company, period: Scope, currency: string, kind: Kind,
  /** El código del producto, o la clave del modelo en su lista. */
  id: string, name: string,
}) {
  const api = useApi()
  const headingId = useId()
  const query = useQuery({
    queryKey: ['products-together', company.id, currency, kind, id, period],
    queryFn: () => (kind === 'modelo' ? api.getModelsTogether : api.getProductsTogether)(company.id, period, currency, id),
  })
  const data = query.data

  return (
    <section aria-labelledby={headingId} className="card stack-sm" aria-busy={query.isFetching}>
      <h4 id={headingId}>{kind === 'modelo' ? t('Modelos que se compran juntos') : t('Productos que se compran juntos')}</h4>
      <ErrorMessage error={query.error} />
      {query.isPending && <p className="muted">{t('Mirando los pedidos…')}</p>}
      {data && <Companions data={data} name={name} kind={kind} />}
      {data && Object.keys(data.definitions).length > 0 && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function Companions({ data, name, kind }: { data: ProductsTogether, name: string, kind: Kind }) {
  const { to } = usePicked()
  if (data.orders === 0) {
    return (
      <div className="notice">
        {t('Las ventas de este periodo no traen número de pedido: no se puede saber qué va junto.')}
      </div>
    )
  }
  return (
    <>
      {data.items.length === 0 ? (
        <p>
          {kind === 'modelo'
            ? t('Ningún modelo coincide con este en {orders} pedidos o más.', { orders: formatInteger(data.min_orders) })
            : t('Ningún producto coincide con este en {orders} pedidos o más.', { orders: formatInteger(data.min_orders) })}{' '}
          {tn('Este va en {n} pedido.', 'Este va en {n} pedidos.', { n: data.product_orders })}
        </p>
      ) : (
        <ul className="group-list together-list">
          {data.items.map((item) => (
            <li key={item.product_ref}>
              <Link to={to(kind, item.product_ref, item.product_name, data.currency)}>{item.product_name ?? item.product_ref}</Link>
              <span>
                {t('En el {percent} de los pedidos con {name} también va ({orders} pedidos).',
                   { percent: formatPercent(item.confidence_pct), name, orders: formatInteger(item.orders_together) })}{' '}
                {t('{times} veces lo esperable.', { times: formatQuantity(item.lift) })}
              </span>
            </li>
          ))}
        </ul>
      )}
      {data.lines_without_order > 0 && (
        <p className="muted small">
          {tn('{n} línea de venta sin número de pedido no cuenta aquí.',
              '{n} líneas de venta sin número de pedido no cuentan aquí.', { n: data.lines_without_order })}
        </p>
      )}
    </>
  )
}
