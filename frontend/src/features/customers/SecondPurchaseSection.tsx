/**
 * De la primera a la segunda compra (IMPROVEMENTS.md, mejora 38; D100): de los clientes cuya
 * primera compra cae en el periodo, cuántos vuelven, cuánto tardan y qué compran. Todas las
 * cifras llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, SecondPurchase } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDate, formatInteger, formatPercent, formatQuantity } from '../../format'
import type { Scope } from '../geography/usePlace'

export function SecondPurchaseSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `second-${currency}`
  const query = useQuery({
    queryKey: ['second-purchase', company.id, currency, period],
    queryFn: () => api.getSecondPurchase(company.id, period, currency),
    placeholderData: keepPreviousData,
  })
  const data = query.data

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={query.isFetching}>
      <div className="section-head">
        <h3 id={id}>De la primera a la segunda compra</h3>
        <p className="muted small">
          Los clientes que compraron por primera vez en el periodo elegido: cuántos vuelven, cuánto
          tardan y qué compran.
        </p>
      </div>
      <ErrorMessage error={query.error} />
      {query.isPending && <p className="muted">Calculando…</p>}
      {data && (data.customers === 0
        ? <div className="notice">Nadie hizo su primera compra en este periodo.</div>
        : <Figures data={data} currency={currency} />)}
      {data && (
        <details className="kpi-definition">
          <summary>¿Cómo se calcula?</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function bucketLabel(from: number, to: number | null | undefined): string {
  return to == null ? 'Más de 365 días' : `De ${from} a ${to} días`
}

function Figures({ data, currency }: { data: SecondPurchase, currency: string }) {
  return (
    <>
      <p className="spend-headline">
        <strong>{formatInteger(data.customers)}</strong> clientes hicieron su primera compra en el
        periodo. <strong>{formatInteger(data.returned)}</strong> han vuelto.
      </p>
      {data.short_history && data.history_from && (
        <div className="notice notice-warn">
          Hay datos desde el {formatDate(data.history_from)}. Muchos de estos clientes pueden haber
          comprado antes.
        </div>
      )}
      <ul className="spend-totals" aria-label={`Clientes en ${currency} que vuelven`}>
        {data.horizons.map((h) => (
          <li key={h.days} className="card">
            <span className="muted small">En {h.days} días</span>
            <strong>
              {h.share_pct !== null ? formatPercent(h.share_pct) : h.customers === 0 ? 'Aún no se sabe' : 'Muy pocos'}
            </strong>
            <span className="muted small">
              {h.customers === 0 ? 'Nadie ha tenido aún ese tiempo'
                : h.share_pct === null ? `Solo ${formatInteger(h.customers)} con ese tiempo: hacen falta 10`
                  : `${formatInteger(h.returned)} de ${formatInteger(h.customers)} clientes`}
            </span>
          </li>
        ))}
      </ul>

      {data.median_days === null
        ? <div className="notice">Con menos de 10 clientes que han vuelto no se puede decir cuánto tardan.</div>
        : (
          <>
            <p className="spend-headline">
              La mitad de quienes vuelven tarda <strong>{formatQuantity(data.median_days)} días</strong> o menos.
            </p>
            <div className="table-wrap">
              <table className="table table-records records-narrow">
                <caption>Días hasta la segunda compra, clientes en {currency}</caption>
                <thead>
                  <tr>
                    <th scope="col">Días</th>
                    <th scope="col" className="num">Clientes</th>
                    <th scope="col" className="num">De quienes vuelven</th>
                  </tr>
                </thead>
                <tbody>
                  {data.distribution.map((b) => (
                    <tr key={b.from_days}>
                      <th scope="row" className="cell-title">{bucketLabel(b.from_days, b.to_days)}</th>
                      <td className="num" data-label="Clientes:">{formatInteger(b.customers)}</td>
                      <td className="num cell-main" data-label="De quienes vuelven:">
                        {b.share_pct === null ? '—' : formatPercent(b.share_pct)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

      {data.first_products.length === 0
        ? <div className="notice">Ningún producto tiene 10 clientes o más que empezaran con él hace 90 días.</div>
        : (
          <>
            {data.average_pct !== null && (
              <p className="muted small">
                De media vuelve el <strong>{formatPercent(data.average_pct)}</strong> en 90 días. Que un
                producto vaya junto a volver no quiere decir que sea la causa.
              </p>
            )}
            <div className="table-wrap">
              <table className="table table-records">
                <caption>Producto de la primera compra y cuántos vuelven en 90 días, en {currency}</caption>
                <thead>
                  <tr>
                    <th scope="col">Producto</th>
                    <th scope="col" className="num">Clientes</th>
                    <th scope="col" className="num">Vuelven</th>
                    <th scope="col" className="num">Porcentaje</th>
                  </tr>
                </thead>
                <tbody>
                  {data.first_products.map((p) => (
                    <tr key={p.product_ref}>
                      <th scope="row" className="cell-title">{p.product_name ?? p.product_ref}</th>
                      <td className="num" data-label="Clientes:">{formatInteger(p.customers)}</td>
                      <td className="num" data-label="Vuelven:">{formatInteger(p.returned)}</td>
                      <td className="num cell-main" data-label="Porcentaje:">
                        {p.share_pct === null ? '—' : formatPercent(p.share_pct)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

      {data.second_products.length > 0 && (
        <div className="table-wrap">
          <table className="table table-records records-narrow">
            <caption>Qué compran en su segunda compra, clientes en {currency}</caption>
            <thead>
              <tr>
                <th scope="col">Producto</th>
                <th scope="col" className="num">Clientes</th>
                <th scope="col" className="num">De quienes vuelven</th>
              </tr>
            </thead>
            <tbody>
              {data.second_products.map((p) => (
                <tr key={p.product_ref}>
                  <th scope="row" className="cell-title">{p.product_name ?? p.product_ref}</th>
                  <td className="num" data-label="Clientes:">{formatInteger(p.customers)}</td>
                  <td className="num cell-main" data-label="De quienes vuelven:">
                    {p.share_pct === null ? '—' : formatPercent(p.share_pct)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
