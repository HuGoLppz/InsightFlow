/** Las existencias de un producto, en su ficha de «Productos» (D102). */

import { useQuery } from '@tanstack/react-query'
import { useId } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatQuantity } from '../../format'
import { t } from '../../i18n'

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
      <h3 id={id} className="card-title">{t('Existencias: {name}', { name })}</h3>
      {item === null
        ? <p>{t('No está en la foto de existencias del {date}.', { date: formatDate(day) })}</p>
        : (
          <ul>
            <li>{t('Había {quantity} unidades el {date}.', { quantity: formatQuantity(item.quantity), date: formatDate(day) })}</li>
            {item.value !== null && item.currency !== null
              ? <li>{t('Valor: {amount}.', { amount: formatAmount(item.value, item.currency) })}</li>
              : <li>{t('Sin valor: no hay coste o la cantidad es negativa.')}</li>}
            {item.coverage_days !== null && <li>{t('Para {days} días al ritmo de venta.', { days: formatQuantity(item.coverage_days) })}</li>}
            {item.stopped && <li>{t('Parado: no se ha vendido en los 90 días anteriores.')}</li>}
          </ul>
        )}
      <p className="small"><Link className="touch-link" to={`/empresas/${company.id}/productos/existencias`}>{t('Ver todas las existencias')}</Link></p>
    </section>
  )
}
