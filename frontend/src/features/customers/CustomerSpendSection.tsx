/**
 * Cuánto gasta un cliente en sus primeros 3, 6 y 12 meses (IMPROVEMENTS.md, mejora 30; D85),
 * por mes de primera compra. Como la retención, mira toda la historia: el lugar elegido cuenta,
 * pero el periodo no. Todas las cifras llegan de la API.
 */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, CustomerSpend } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatInteger } from '../../format'
import { placeOf, type Scope } from '../geography/usePlace'
import { shortLabel } from '../panel/chartLabels'
import { t, tn, tx } from '../../i18n'

const MISSING: Record<string, () => string> = {
  small: () => t('Menos de 10 clientes'), incomplete: () => t('Aún no se sabe'),
}

export function CustomerSpendSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `spend-${currency}`
  const place = placeOf(period)
  const spend = useQuery({
    queryKey: ['customer-spend', company.id, currency, place],
    queryFn: () => api.getCustomerSpend(company.id, place, currency),
  })
  const data = spend.data

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={spend.isFetching}>
      <div className="section-head">
        <h3 id={id}>{t('Cuánto gasta un cliente con el tiempo')}</h3>
        <p className="muted small">
          {t('Gasto medio acumulado por cliente desde su primera compra, contando también a los que no volvieron. No depende del periodo elegido arriba.')}
        </p>
      </div>
      <ErrorMessage error={spend.error} />
      {spend.isPending && <Loading shape="table" text={t('Calculando…')} />}
      {data && (data.cohorts.length === 0
        ? <div className="notice">{t('No hay compras con cliente identificado.')}</div>
        : <SpendFigures data={data} currency={currency} />)}
      {data && (
        <details className="kpi-definition">
          <summary>{t('¿Cómo se calcula?')}</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function SpendFigures({ data, currency }: { data: CustomerSpend, currency: string }) {
  // La frase de arriba: a los 6 meses, o a los 3 si aún no hay 6.
  const headline = [6, 3].map((months) => data.summary.find((t) => t.months === months))
    .find((t) => t && t.average !== null)
  const early = data.summary.some((t) => t.short_history)
  return (
    <>
      {headline?.average != null
        ? (
          <p className="spend-headline">
            {tx('Un cliente nuevo gasta de media <b>{amount}</b> en sus primeros {months} meses.',
                { amount: formatAmount(headline.average, currency), months: headline.months,
                  b: (text) => <strong>{text}</strong> })}
          </p>
        )
        : (
          <div className="notice">
            {t('Aún no se puede saber: hace falta un grupo de 10 clientes o más con 3 meses completos.')}
          </div>
        )}
      {early && data.history_from && (
        <div className="notice notice-warn">
          {t('Hay datos desde el {date}. En los grupos marcados con †, muchos ya podían ser clientes antes, así que gastan más de lo que gastará un cliente nuevo.',
             { date: formatDate(data.history_from) })}
        </div>
      )}
      <ul className="spend-totals" aria-label={t('Gasto medio de un cliente en {currency}', { currency })}>
        {data.summary.map((total) => (
          <li key={total.months} className="card">
            <span className="muted small">{t('En {months} meses', { months: total.months })}</span>
            <strong>{total.average === null ? t('Aún no se sabe') : formatAmount(total.average, currency)}</strong>
            {total.average !== null && <span className="muted small">{tn('{n} clientes', '{n} clientes', { n: total.customers })}</span>}
          </li>
        ))}
      </ul>
      <details className="spend-months">
        <summary>{t('Ver el gasto según el mes de la primera compra')}</summary>
        <div className="table-wrap">
          <table className="table table-records">
            <caption>{t('Gasto medio por cliente en {currency}, por mes de su primera compra', { currency })}</caption>
            <thead>
              <tr>
                <th scope="col">{t('Primera compra')}</th>
                <th scope="col" className="num">{t('Clientes')}</th>
                {data.summary.map((total) => <th key={total.months} scope="col" className="num">{t('En {months} meses', { months: total.months })}</th>)}
              </tr>
            </thead>
            <tbody>
              {data.cohorts.filter((c) => c.customers > 0).map((c) => (
                <tr key={c.month}>
                  <th scope="row" className="cell-title">{shortLabel(c.month, 'month')}{c.short_history && ' †'}</th>
                  <td className="num" data-label={t('Clientes:')}>{formatInteger(c.customers)}</td>
                  {c.spend.map((s) => (
                    <td key={s.months} className="num" data-label={t('En {months} meses:', { months: s.months })}>
                      {s.average === null
                        ? <span className="muted">{MISSING[s.reason ?? 'incomplete']?.()}</span>
                        : formatAmount(s.average)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  )
}
