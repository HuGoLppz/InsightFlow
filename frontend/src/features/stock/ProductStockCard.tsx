/** Las existencias de un producto, en su ficha de «Productos» (D102). */

import { useQuery } from '@tanstack/react-query'
import { useId } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatQuantity } from '../../format'

export function ProductStockCard({ company, product, name }: { company: Company, product: string, name: string }) {
  const api = useApi()
  const id = useId()
  const stock = useQuery({
    queryKey: ['stock', company.id, 'product', product],
    queryFn: () => api.getProductStock(company.id, product),
  })
  if (stock.isError) return <ErrorMessage error={stock.error} />
  // Sin ninguna foto no hay nada que decir.
  if (!stock.data?.snapshot_date) return null
  const { snapshot_date: day, item } = stock.data

  return (
    <section aria-labelledby={id} className="card stack-sm product-section">
      <h3 id={id} className="card-title">Existencias: {name}</h3>
      {item === null
        ? <p>No está en la foto de existencias del {formatDate(day)}.</p>
        : (
          <ul>
            <li>Había {formatQuantity(item.quantity)} unidades el {formatDate(day)}.</li>
            {item.value !== null && item.currency !== null
              ? <li>Valor: {formatAmount(item.value, item.currency)}.</li>
              : <li>Sin valor: no hay coste o la cantidad es negativa.</li>}
            {item.coverage_days !== null && <li>Para {formatQuantity(item.coverage_days)} días al ritmo de venta.</li>}
            {item.stopped && <li>Parado: no se ha vendido en los 90 días anteriores.</li>}
          </ul>
        )}
      <p className="small"><Link className="touch-link" to={`/empresas/${company.id}/existencias`}>Ver todas las existencias</Link></p>
    </section>
  )
}
