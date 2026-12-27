/**
 * Un pedido (D87): fecha, cliente, líneas y totales por moneda, y de qué carga viene. Un número
 * puede repetirse en varias cargas: se enseña cada una por separado y se avisa.
 */

import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, OrderLoad } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatInteger, formatQuantity } from '../../format'
import { lineTypeLabel } from '../../labels'
import './search.css'

export function OrderPage({ company }: { company: Company }) {
  const api = useApi()
  const [params] = useSearchParams()
  const number = params.get('numero')
  const order = useQuery({
    queryKey: ['order', company.id, number],
    queryFn: () => api.getOrder(company.id, number!),
    enabled: Boolean(number),
  })

  return (
    <>
      <header className="page-header">
        <h1>{number ? `Pedido ${number}` : 'Pedido'}</h1>
        <p className="muted">De las ventas confirmadas de {company.name}.</p>
      </header>
      {!number && <p className="notice">Falta el número de pedido. Búscalo en el buscador (Ctrl+K).</p>}
      {number && order.isPending && <p className="muted">Cargando…</p>}
      <ErrorMessage error={order.error} />
      {order.data && (
        <div className="stack panel">
          {order.data.loads.length > 1 && (
            <p className="notice">
              Hay {formatInteger(order.data.loads.length)} cargas con el número {order.data.number}. Se
              muestran por separado y no se suman: pueden ser pedidos distintos o el mismo importado dos veces.
            </p>
          )}
          {order.data.loads.map((load) => <Load key={load.batch_id} company={company} load={load} />)}
        </div>
      )}
    </>
  )
}

function Load({ company, load }: { company: Company, load: OrderLoad }) {
  const headingId = `order-load-${load.batch_id}`
  const currency = load.totals[0]?.currency
  return (
    <section aria-labelledby={headingId} className="stack-sm">
      <h2 id={headingId}>En {load.file_name}</h2>
      <p>
        {formatDate(load.date)} ·{' '}
        {load.customers.length === 0 ? 'Sin cliente' : load.customers.map((customer) => (
          <span key={customer}>
            Cliente <Link className="touch-link" to={`/empresas/${company.id}/clientes/ficha?${new URLSearchParams(
              { cliente: customer, moneda: currency })}`}>{customer}</Link>{' '}
          </span>
        ))}
        {' · '}Carga <Link className="touch-link" to={`/empresas/${company.id}/cargas/${load.batch_id}`}>{load.file_name}</Link>
      </p>
      <div className="table-wrap">
        <table className="table table-records records-wide">
          <caption>Líneas del pedido</caption>
          <thead>
            <tr>
              <th scope="col">Producto</th>
              <th scope="col">Tipo</th>
              <th scope="col">Fecha</th>
              <th scope="col" className="num">Cantidad</th>
              <th scope="col" className="num">Precio</th>
              <th scope="col" className="num">Importe</th>
            </tr>
          </thead>
          <tbody>
            {load.lines.map((line, index) => (
              <tr key={`${line.source_row_number}-${index}`}>
                <td className="product-name cell-title">
                  {line.product_name ?? line.product_ref ?? 'Sin producto'}
                  {line.product_name && line.product_ref && <small>{line.product_ref}</small>}
                </td>
                <td data-label="Tipo">{lineTypeLabel(line.line_type)}</td>
                <td className="nowrap" data-label="Fecha">{formatDate(line.date)}</td>
                <td className="num" data-label="Cantidad">{line.quantity === null ? '—' : formatQuantity(line.quantity)}</td>
                <td className="num" data-label="Precio">{line.unit_price === null ? '—' : formatAmount(line.unit_price)}</td>
                <td className="num cell-main" data-unit={line.currency}>{formatAmount(line.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className="order-totals">
        {load.totals.map((total) => (
          <div key={total.currency}>
            <dt>Ventas netas</dt>
            <dd>{formatAmount(total.net_sales, total.currency)}</dd>
            {Number(total.other) !== 0 && (
              <>
                <dt>Envíos y otros conceptos</dt>
                <dd>{formatAmount(total.other, total.currency)}</dd>
              </>
            )}
          </div>
        ))}
      </dl>
      <p className="muted small">
        Las ventas netas suman ventas, anulaciones, devoluciones y descuentos, como en el panel.
      </p>
    </section>
  )
}
