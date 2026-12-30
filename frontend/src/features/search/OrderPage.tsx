/**
 * Un pedido (D87): fecha, cliente, líneas y totales por moneda, y de qué carga viene. Un número
 * puede repetirse en varias cargas: se enseña cada una por separado y se avisa.
 */

import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, OrderLoad } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { currencySign, formatAmount, formatDate, formatQuantity } from '../../format'
import { lineTypeLabel } from '../../labels'
import './search.css'
import { t, tn, tx } from '../../i18n'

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
      <PageHeader title={number ? t('Pedido {number}', { number }) : t('Pedido')}>
        <p>{t('De las ventas confirmadas de {company}.', { company: company.name })}</p>
      </PageHeader>
      {!number && <p className="notice">{t('Falta el número de pedido. Búscalo en el buscador (Ctrl+K).')}</p>}
      {number && order.isPending && <Loading />}
      <ErrorMessage error={order.error} />
      {order.data && (
        <div className="stack panel">
          {order.data.loads.length > 1 && (
            <p className="notice">
              {tn('Hay {n} cargas con el número {number}. Se muestran por separado y no se suman: pueden ser pedidos distintos o el mismo importado dos veces.',
                'Hay {n} cargas con el número {number}. Se muestran por separado y no se suman: pueden ser pedidos distintos o el mismo importado dos veces.',
                { n: order.data.loads.length, number: order.data.number })}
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
      <h2 id={headingId}>{t('En {file}', { file: load.file_name })}</h2>
      <p>
        {formatDate(load.date)} ·{' '}
        {load.customers.length === 0 ? t('Sin cliente') : load.customers.map((customer) => (
          <span key={customer}>
            {tx('Cliente <a>{customer}</a>', {
              customer,
              a: (text) => <Link className="touch-link" to={`/empresas/${company.id}/clientes/ficha?${new URLSearchParams(
                { cliente: customer, moneda: currency })}`}>{text}</Link>,
            })}{' '}
          </span>
        ))}
        {' · '}
        {tx('Carga <a>{file}</a>', {
          file: load.file_name,
          a: (text) => <Link className="touch-link" to={`/empresas/${company.id}/datos/cargas/${load.batch_id}`}>{text}</Link>,
        })}
      </p>
      <div className="table-wrap">
        <table className="table table-records records-wide">
          <caption>{t('Líneas del pedido')}</caption>
          <thead>
            <tr>
              <th scope="col">{t('Producto')}</th>
              <th scope="col">{t('Tipo')}</th>
              <th scope="col">{t('Fecha')}</th>
              <th scope="col" className="num">{t('Cantidad')}</th>
              <th scope="col" className="num">{t('Precio')}</th>
              <th scope="col" className="num">{t('Importe')}</th>
            </tr>
          </thead>
          <tbody>
            {load.lines.map((line, index) => (
              <tr key={`${line.source_row_number}-${index}`}>
                <td className="product-name cell-title">
                  {line.product_name ?? line.product_ref ?? t('Sin producto')}
                  {line.product_name && line.product_ref && <small>{line.product_ref}</small>}
                </td>
                <td data-label={t('Tipo')}>{lineTypeLabel(line.line_type)}</td>
                <td className="nowrap" data-label={t('Fecha')}>{formatDate(line.date)}</td>
                <td className="num" data-label={t('Cantidad')}>{line.quantity === null ? '—' : formatQuantity(line.quantity)}</td>
                <td className="num" data-label={t('Precio')}>{line.unit_price === null ? '—' : formatAmount(line.unit_price)}</td>
                <td className="num cell-main" data-unit={currencySign(line.currency)}>{formatAmount(line.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <dl className="order-totals">
        {load.totals.map((total) => (
          <div key={total.currency}>
            <dt>{t('Ventas netas')}</dt>
            <dd>{formatAmount(total.net_sales, total.currency)}</dd>
            {Number(total.other) !== 0 && (
              <>
                <dt>{t('Envíos y otros conceptos')}</dt>
                <dd>{formatAmount(total.other, total.currency)}</dd>
              </>
            )}
          </div>
        ))}
      </dl>
      <p className="muted small">
        {t('Las ventas netas suman ventas, anulaciones, devoluciones y descuentos, como en «Hoy».')}
      </p>
    </section>
  )
}
