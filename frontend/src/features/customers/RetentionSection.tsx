/**
 * Qué parte de los clientes vuelve a comprar en los meses siguientes a su primera compra
 * (IMPROVEMENTS.md, mejora 8; D77), en un mapa de calor de un solo color.
 *
 * Mira toda la historia: el lugar elegido cuenta, pero el periodo no. Los porcentajes llegan
 * de la API; aquí solo se decide la intensidad del fondo, y la cifra está en cada celda.
 */

import { useQuery } from '@tanstack/react-query'
import type { CSSProperties } from 'react'
import { useApi } from '../../api/context'
import type { Company, Retention } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatDate, formatInteger, formatPercent } from '../../format'
import type { Scope } from '../geography/usePlace'
import { shortLabel } from '../panel/chartLabels'

// Lo más intenso del fondo: con más acento, la tinta perdería contraste.
const MAX_TINT = 50

export function RetentionSection({ company, period, currency }: {
  company: Company, period: Scope, currency: string,
}) {
  const api = useApi()
  const id = `retention-${currency}`
  const { country, region } = period
  const retention = useQuery({
    queryKey: ['retention', company.id, currency, country, region],
    queryFn: () => api.getRetention(company.id, { country, region }, currency),
  })
  const data = retention.data
  const shown = data?.cohorts.some((c) => c.months.length > 0)

  return (
    <section aria-labelledby={id} className="stack-sm" aria-busy={retention.isFetching}>
      <div className="section-head">
        <h3 id={id}>Cuántos clientes vuelven</h3>
        <p className="muted small">
          De los clientes que compraron por primera vez en cada mes, qué parte volvió a comprar en los
          meses siguientes. No depende del periodo elegido arriba.
        </p>
      </div>
      <ErrorMessage error={retention.error} />
      {retention.isPending && <p className="muted">Calculando…</p>}
      {data && !shown && (
        <div className="notice">
          {data.cohorts.length === 0
            ? 'No hay compras con cliente identificado.'
            : 'Aún no se puede saber cuántos vuelven: hacen falta datos de más de un mes.'}
        </div>
      )}
      {data && shown && <RetentionTable data={data} currency={currency} />}
      {data && (
        <details className="kpi-definition">
          <summary>¿Cómo se calcula?</summary>
          {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
        </details>
      )}
    </section>
  )
}

function RetentionTable({ data, currency }: { data: Retention, currency: string }) {
  const cells = data.cohorts.flatMap((c) => c.months)
  const columns = Math.max(...data.cohorts.map((c) => c.months.length))
  const highest = Math.max(...cells.map((m) => Number(m.share_pct ?? 0)))
  const early = data.cohorts.some((c) => c.short_history)
  const unfinished = data.cohorts.some((c) => !c.complete)

  return (
    <>
      {early && data.history_from && (
        <div className="notice notice-warn">
          Hay datos desde el {formatDate(data.history_from)}. En los grupos marcados con †, muchos ya
          podían ser clientes antes, así que parece que vuelven más de lo que vuelven los nuevos.
        </div>
      )}
      <div className="table-wrap">
        <table className="table table-sticky retention">
          <caption>Clientes en {currency} que vuelven a comprar, por mes de su primera compra</caption>
          <thead>
            <tr>
              <th scope="col" rowSpan={2}>Primera compra</th>
              <th scope="col" rowSpan={2} className="num">Clientes</th>
              <th scope="colgroup" colSpan={columns} className="retention-after">Meses después</th>
            </tr>
            <tr>
              {Array.from({ length: columns }, (_, i) => <th key={i} scope="col" className="num">{i + 1}</th>)}
            </tr>
          </thead>
          <tbody>
            {data.cohorts.map((c) => (
              <tr key={c.month}>
                <th scope="row" className="nowrap">{shortLabel(c.month, 'month')}{c.short_history && ' †'}</th>
                <td className="num nowrap">{formatInteger(c.customers)}{!c.complete && ' *'}</td>
                {c.months.map((m, i) => (
                  <td key={i} className={`num nowrap retention-cell${m.complete ? '' : ' unfinished'}`}
                      style={{ '--tint': `${highest > 0 ? Number(m.share_pct ?? 0) / highest * MAX_TINT : 0}%` } as CSSProperties}
                      title={m.share_pct === null ? undefined
                        : `${formatInteger(m.customers)} de ${formatInteger(c.customers)} clientes`}>
                    {m.share_pct === null ? '—' : formatPercent(m.share_pct)}{!m.complete && ' *'}
                  </td>
                ))}
                {c.months.length < columns && <td colSpan={columns - c.months.length} />}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        {unfinished && data.last_day && <>* Mes sin terminar: hay datos hasta el {formatDate(data.last_day)}. </>}
        — Sin porcentaje: el grupo tiene menos de 10 clientes.
      </p>
    </>
  )
}
