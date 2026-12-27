/**
 * Con qué productos se vende el elegido en el mismo pedido (IMPROVEMENTS.md, mejora 10; D84).
 * No dice que uno haga comprar el otro. Las cifras llegan de la API.
 */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, ProductsTogether } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatInteger, formatPercent, formatQuantity } from '../../format'
import type { Scope } from '../geography/usePlace'
import { t, tn } from '../../i18n'

export function TogetherCard({ company, period, currency, product, name }: {
  company: Company, period: Scope, currency: string, product: string, name: string,
}) {
  const api = useApi()
  const id = `together-${currency}`
  const query = useQuery({
    queryKey: ['products-together', company.id, currency, product, period],
    queryFn: () => api.getProductsTogether(company.id, period, currency, product),
  })
  const data = query.data

  return (
    <section aria-labelledby={id} className="card stack-sm" aria-busy={query.isFetching}>
      <h3 id={id}>{t('Productos que se compran juntos')}</h3>
      <ErrorMessage error={query.error} />
      {query.isPending && <p className="muted">{t('Mirando los pedidos…')}</p>}
      {data && <Companions data={data} name={name} />}
      {data && Object.keys(data.definitions).length > 0 && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function Companions({ data, name }: { data: ProductsTogether, name: string }) {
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
          {t('Ningún producto coincide con este en {orders} pedidos o más.', { orders: formatInteger(data.min_orders) })}{' '}
          {tn('Este va en {n} pedido.', 'Este va en {n} pedidos.', { n: data.product_orders })}
        </p>
      ) : (
        <ul className="group-list together-list">
          {data.items.map((item) => (
            <li key={item.product_ref}>
              <strong>{item.product_name ?? item.product_ref}</strong>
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
