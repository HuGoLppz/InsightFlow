/**
 * De la primera a la segunda compra (IMPROVEMENTS.md, mejora 38; D100): de los clientes cuya
 * primera compra cae en el periodo, cuántos vuelven, cuánto tardan y qué compran. Todas las
 * cifras llegan de la API.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, SecondPurchase } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDate, formatInteger, formatPercent, formatQuantity } from '../../format'
import type { Scope } from '../geography/usePlace'
import { t, tx } from '../../i18n'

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
        <h3 id={id}>{t('De la primera a la segunda compra')}</h3>
        <p className="muted small">
          {t('Los clientes que compraron por primera vez en el periodo elegido: cuántos vuelven, cuánto tardan y qué compran.')}
        </p>
      </div>
      <ErrorMessage error={query.error} />
      {query.isPending && <Loading shape="rows" text={t('Calculando…')} />}
      {data && (data.customers === 0
        ? <div className="notice">{t('Nadie hizo su primera compra en este periodo.')}</div>
        : <Figures data={data} currency={currency} />)}
      {data && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function bucketLabel(from: number, to: number | null | undefined): string {
  return to == null ? t('Más de 365 días') : t('De {from} a {to} días', { from, to })
}

function Figures({ data, currency }: { data: SecondPurchase, currency: string }) {
  return (
    <>
      <p className="spend-headline">
        {tx('<b>{customers}</b> clientes hicieron su primera compra en el periodo. <b>{returned}</b> han vuelto.',
            { customers: formatInteger(data.customers), returned: formatInteger(data.returned),
              b: (text) => <strong>{text}</strong> })}
      </p>
      {data.short_history && data.history_from && (
        <div className="notice notice-warn">
          {t('Hay datos desde el {date}. Muchos de estos clientes pueden haber comprado antes.',
             { date: formatDate(data.history_from) })}
        </div>
      )}
      <ul className="spend-totals" aria-label={t('Clientes en {currency} que vuelven', { currency })}>
        {data.horizons.map((h) => (
          <li key={h.days} className="card">
            <span className="muted small">{t('En {days} días', { days: h.days })}</span>
            <strong>
              {h.share_pct !== null ? formatPercent(h.share_pct) : h.customers === 0 ? t('Aún no se sabe') : t('Muy pocos')}
            </strong>
            <span className="muted small">
              {h.customers === 0 ? t('Nadie ha tenido aún ese tiempo')
                : h.share_pct === null ? t('Solo {customers} con ese tiempo: hacen falta 10', { customers: formatInteger(h.customers) })
                  : t('{returned} de {total} clientes', { returned: formatInteger(h.returned), total: formatInteger(h.customers) })}
            </span>
          </li>
        ))}
      </ul>

      {data.median_days === null
        ? <div className="notice">{t('Con menos de 10 clientes que han vuelto no se puede decir cuánto tardan.')}</div>
        : (
          <>
            <p className="spend-headline">
              {tx('La mitad de quienes vuelven tarda <b>{days} días</b> o menos.',
                  { days: formatQuantity(data.median_days), b: (text) => <strong>{text}</strong> })}
            </p>
            <div className="table-wrap">
              <table className="table table-records records-narrow">
                <caption>{t('Días hasta la segunda compra, clientes en {currency}', { currency })}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('Días')}</th>
                    <th scope="col" className="num">{t('Clientes')}</th>
                    <th scope="col" className="num">{t('De quienes vuelven')}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.distribution.map((b) => (
                    <tr key={b.from_days}>
                      <th scope="row" className="cell-title">{bucketLabel(b.from_days, b.to_days)}</th>
                      <td className="num" data-label={t('Clientes:')}>{formatInteger(b.customers)}</td>
                      <td className="num cell-main" data-label={t('De quienes vuelven:')}>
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
        ? <div className="notice">{t('Ningún producto tiene 10 clientes o más que empezaran con él hace 90 días.')}</div>
        : (
          <>
            {data.average_pct !== null && (
              <p className="muted small">
                {tx('De media vuelve el <b>{percent}</b> en 90 días. Que un producto vaya junto a volver no quiere decir que sea la causa.',
                    { percent: formatPercent(data.average_pct), b: (text) => <strong>{text}</strong> })}
              </p>
            )}
            <div className="table-wrap">
              <table className="table table-records">
                <caption>{t('Producto de la primera compra y cuántos vuelven en 90 días, en {currency}', { currency })}</caption>
                <thead>
                  <tr>
                    <th scope="col">{t('Producto')}</th>
                    <th scope="col" className="num">{t('Clientes')}</th>
                    <th scope="col" className="num">{t('Vuelven')}</th>
                    <th scope="col" className="num">{t('Porcentaje')}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.first_products.map((p) => (
                    <tr key={p.product_ref}>
                      <th scope="row" className="cell-title">{p.product_name ?? p.product_ref}</th>
                      <td className="num" data-label={t('Clientes:')}>{formatInteger(p.customers)}</td>
                      <td className="num" data-label={t('Vuelven:')}>{formatInteger(p.returned)}</td>
                      <td className="num cell-main" data-label={t('Porcentaje:')}>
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
            <caption>{t('Qué compran en su segunda compra, clientes en {currency}', { currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Producto')}</th>
                <th scope="col" className="num">{t('Clientes')}</th>
                <th scope="col" className="num">{t('De quienes vuelven')}</th>
              </tr>
            </thead>
            <tbody>
              {data.second_products.map((p) => (
                <tr key={p.product_ref}>
                  <th scope="row" className="cell-title">{p.product_name ?? p.product_ref}</th>
                  <td className="num" data-label={t('Clientes:')}>{formatInteger(p.customers)}</td>
                  <td className="num cell-main" data-label={t('De quienes vuelven:')}>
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
