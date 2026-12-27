/**
 * El informe mensual (D90): una o dos hojas A4 que el navegador imprime o guarda como PDF.
 * No calcula nada: reúne lo que ya dan los demás análisis. Sin identificadores de clientes,
 * porque el informe se comparte. El mes va en la dirección (?mes=2026-11).
 */

import { useIsFetching, useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatPercent } from '../../format'
import { canImport } from '../../permissions'
import { monthName } from '../targets/months'
import { addMonths, defaultMonth, monthDays, monthsBetween } from './month'
import { ReportMailCard } from './ReportMailCard'
import { Countries, Customers, Evolution, Figures, Products } from './ReportSections'
import { noteDates } from '../notes/noteDates'
import './Report.css'

export function ReportPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({ queryKey: ['coverage', company.id], queryFn: () => api.getCoverage(company.id) })
  const first = coverage.data?.first_day
  const last = coverage.data?.last_day

  return (
    <div className="report-page">
      {coverage.isPending && <p className="muted">Cargando…</p>}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (first && last
        ? <Report company={company} first={first} last={last} />
        : (
          <div className="card empty-state">
            <h1>Informe del mes</h1>
            <p className="muted">Aún no hay ventas confirmadas: no hay nada que resumir.</p>
            {canImport(company) && (
              <Link to={`/empresas/${company.id}/importar`} className="btn btn-primary">Importar un archivo</Link>
            )}
          </div>
        ))}
    </div>
  )
}

function Report({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const months = monthsBetween(first, last)
  const asked = params.get('mes')
  const month = asked && months.includes(asked) ? asked : defaultMonth(first, last)
  const period = monthDays(month)
  const before = monthDays(addMonths(month, -1))
  const fetching = useIsFetching()

  const summary = useQuery({
    queryKey: ['report-summary', company.id, month],
    queryFn: () => api.getIndicators(company.id, period, 'custom', before),
  })
  const progress = useQuery({
    queryKey: ['target-progress', company.id, month],
    queryFn: () => api.getTargetProgress(company.id, period.from),
  })
  const currencies = summary.data?.current.by_currency.map((c) => c.currency) ?? []

  return (
    <>
      <div className="card report-controls no-print">
        <div className="field">
          <label htmlFor="report-month">Mes del informe</label>
          <select id="report-month" className="select" value={month}
                  onChange={(e) => setParams({ mes: e.target.value }, { replace: true })}>
            {months.map((m) => <option key={m} value={m}>{monthName(`${m}-01`)}</option>)}
          </select>
        </div>
        <button type="button" className="btn btn-primary" disabled={fetching > 0} onClick={() => window.print()}>
          Imprimir o guardar como PDF
        </button>
        <p className="muted small">En la ventana de impresión, elige «Guardar como PDF» para tener el archivo.</p>
      </div>

      <article className="report card">
        <header className="report-header">
          <p className="report-company">{company.name}</p>
          <h1>Informe de {monthName(period.from)}</h1>
          <p className="report-note">
            Ventas confirmadas de todo el mes, por días de {company.timezone}.
            {last < period.to && ` Mes incompleto: los datos llegan hasta el ${formatDate(last)}.`}
            {first > period.from && ` Mes incompleto: los datos empiezan el ${formatDate(first)}.`}
          </p>
        </header>
        <ErrorMessage error={summary.error ?? progress.error} />
        {summary.data && currencies.length === 0 && <p>No hay ventas en este mes.</p>}
        {summary.data && currencies.map((currency) => {
          const goal = progress.data?.items.find((i) => i.currency === currency)
          return (
            <section key={currency} className="report-currency" aria-labelledby={`report-${currency}`}>
              <h2 id={`report-${currency}`}>Ventas en {currency}</h2>
              <Figures month={month} currency={currency} summary={summary.data} />
              {goal && (
                <p className="report-goal">
                  <strong>Objetivo del mes:</strong> {formatAmount(goal.target, currency)}. Se ha llegado al{' '}
                  {formatPercent(goal.percent)} del objetivo
                  {Number(goal.remaining) > 0 && `; faltan ${formatAmount(goal.remaining, currency)}`}
                  {Number(goal.excess) > 0 && `; lo supera en ${formatAmount(goal.excess, currency)}`}.
                </p>
              )}
              <Evolution company={company} month={month} currency={currency} first={first} />
              <div className="report-columns">
                <Products company={company} month={month} currency={currency} />
                <Countries company={company} month={month} currency={currency} />
              </div>
              <Customers company={company} month={month} currency={currency} first={first} />
            </section>
          )
        })}
        <MonthNotes company={company} period={period} />
        <footer className="report-note">
          Ventas netas: ventas menos anulaciones, devoluciones y descuentos; sin envíos ni comisiones.
          Cada moneda va aparte. La variación compara con el mes anterior entero.
        </footer>
      </article>

      <ReportMailCard company={company} />
    </>
  )
}

/** Las notas de los gráficos que tocan el mes (D104), en pantalla y en papel. */
function MonthNotes({ company, period }: { company: Company, period: { from: string, to: string } }) {
  const api = useApi()
  const notes = useQuery({
    queryKey: ['notes', company.id, period.from, period.to],
    queryFn: () => api.listNotes(company.id, period.from, period.to),
  })
  if (!notes.data?.length) return null
  return (
    <section className="report-block report-notes" aria-labelledby="report-notes">
      <h2 id="report-notes">Notas del mes</h2>
      <ul>
        {notes.data.map((note) => <li key={note.id}><strong>{noteDates(note)}:</strong> {note.text}</li>)}
      </ul>
    </section>
  )
}
