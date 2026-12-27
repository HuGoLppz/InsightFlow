/**
 * Cuánto gasta un cliente en sus primeros 3, 6 y 12 meses (IMPROVEMENTS.md, mejora 30; D85),
 * por mes de primera compra. Como la retención, mira toda la historia: el lugar elegido cuenta,
 * pero el periodo no. Todas las cifras llegan de la API.
 */

import { useQuery } from '@tanstack/react-query'
import { useApi } from '../../api/context'
import type { Company, CustomerSpend } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatInteger } from '../../format'
import type { Scope } from '../geography/usePlace'
import { shortLabel } from '../panel/chartLabels'

const MISSING: Record<string, string> = { small: 'Menos de 10 clientes', incomplete: 'Aún no se sabe' }

export function CustomerSpendSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `spend-${currency}`
  const { country, region } = period
  const spend = useQuery({
    queryKey: ['customer-spend', company.id, currency, country, region],
    queryFn: () => api.getCustomerSpend(company.id, { country, region }, currency),
  })
  const data = spend.data

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={spend.isFetching}>
      <div className="section-head">
        <h3 id={id}>Cuánto gasta un cliente con el tiempo</h3>
        <p className="muted small">
          Gasto medio acumulado por cliente desde su primera compra, contando también a los que no
          volvieron. No depende del periodo elegido arriba.
        </p>
      </div>
      <ErrorMessage error={spend.error} />
      {spend.isPending && <p className="muted">Calculando…</p>}
      {data && (data.cohorts.length === 0
        ? <div className="notice">No hay compras con cliente identificado.</div>
        : <SpendFigures data={data} currency={currency} />)}
      {data && (
        <details className="kpi-definition">
          <summary>¿Cómo se calcula?</summary>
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
            Un cliente nuevo gasta de media <strong>{formatAmount(headline.average, currency)}</strong>{' '}
            en sus primeros {headline.months} meses.
          </p>
        )
        : (
          <div className="notice">
            Aún no se puede saber: hace falta un grupo de 10 clientes o más con 3 meses completos.
          </div>
        )}
      {early && data.history_from && (
        <div className="notice notice-warn">
          Hay datos desde el {formatDate(data.history_from)}. En los grupos marcados con †, muchos ya
          podían ser clientes antes, así que gastan más de lo que gastará un cliente nuevo.
        </div>
      )}
      <ul className="spend-totals" aria-label={`Gasto medio de un cliente en ${currency}`}>
        {data.summary.map((t) => (
          <li key={t.months} className="card">
            <span className="muted small">En {t.months} meses</span>
            <strong>{t.average === null ? 'Aún no se sabe' : formatAmount(t.average, currency)}</strong>
            {t.average !== null && <span className="muted small">{formatInteger(t.customers)} clientes</span>}
          </li>
        ))}
      </ul>
      <div className="table-wrap">
        <table className="table table-records">
          <caption>Gasto medio por cliente en {currency}, por mes de su primera compra</caption>
          <thead>
            <tr>
              <th scope="col">Primera compra</th>
              <th scope="col" className="num">Clientes</th>
              {data.summary.map((t) => <th key={t.months} scope="col" className="num">En {t.months} meses</th>)}
            </tr>
          </thead>
          <tbody>
            {data.cohorts.filter((c) => c.customers > 0).map((c) => (
              <tr key={c.month}>
                <th scope="row" className="cell-title">{shortLabel(c.month, 'month')}{c.short_history && ' †'}</th>
                <td className="num" data-label="Clientes:">{formatInteger(c.customers)}</td>
                {c.spend.map((s) => (
                  <td key={s.months} className="num" data-label={`En ${s.months} meses:`}>
                    {s.average === null
                      ? <span className="muted">{MISSING[s.reason ?? 'incomplete']}</span>
                      : formatAmount(s.average)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
