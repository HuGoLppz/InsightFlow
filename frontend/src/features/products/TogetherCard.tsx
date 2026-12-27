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
      <h3 id={id}>Productos que se compran juntos</h3>
      <ErrorMessage error={query.error} />
      {query.isPending && <p className="muted">Mirando los pedidos…</p>}
      {data && <Companions data={data} name={name} />}
      {data && Object.keys(data.definitions).length > 0 && (
        <details className="kpi-definition">
          <summary>¿Cómo se calcula?</summary>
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
        Las ventas de este periodo no traen número de pedido: no se puede saber qué va junto.
      </div>
    )
  }
  return (
    <>
      {data.items.length === 0 ? (
        <p>
          Ningún producto coincide con este en {formatInteger(data.min_orders)} pedidos o más. Este va
          en {formatInteger(data.product_orders)} {data.product_orders === 1 ? 'pedido' : 'pedidos'}.
        </p>
      ) : (
        <ul className="group-list together-list">
          {data.items.map((item) => (
            <li key={item.product_ref}>
              <strong>{item.product_name ?? item.product_ref}</strong>
              <span>
                En el {formatPercent(item.confidence_pct)} de los pedidos con {name} también va
                {' '}({formatInteger(item.orders_together)} pedidos).{' '}
                {formatQuantity(item.lift)} veces más de lo esperable.
              </span>
            </li>
          ))}
        </ul>
      )}
      {data.lines_without_order > 0 && (
        <p className="muted small">
          {formatInteger(data.lines_without_order)}{' '}
          {data.lines_without_order === 1 ? 'línea de venta sin número de pedido no cuenta'
            : 'líneas de venta sin número de pedido no cuentan'} aquí.
        </p>
      )}
    </>
  )
}
