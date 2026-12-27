/**
 * Cuadrar con tu programa (D91): se escribe el total que da el programa de la tienda y se ve
 * en qué se diferencia de las ventas netas. Las cifras las calcula la API; aquí solo se enseñan.
 */

import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, Reconciliation, ReconciliationQuery } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatInteger } from '../../format'
import { parseTotal } from './parseTotal'
import './Reconciliation.css'

const INCLUDES = [
  ['includes_tax', 'Lleva los impuestos (IVA)'],
  ['includes_shipping', 'Suma los gastos de envío'],
  ['after_returns', 'Ya tiene restadas las devoluciones y anulaciones'],
  ['after_discounts', 'Ya tiene restados los descuentos'],
  ['includes_other', 'Suma otros cargos (comisiones, ajustes o líneas sin clasificar)'],
] as const

type Include = (typeof INCLUDES)[number][0]

const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/

export function ReconciliationPage({ company }: { company: Company }) {
  const api = useApi()
  const [params] = useSearchParams()
  const given = (name: string) => (ISO_DAY.test(params.get(name) ?? '') ? params.get(name)! : '')
  const [from, setFrom] = useState(given('desde'))
  const [to, setTo] = useState(given('hasta'))
  const [chosen, setCurrency] = useState('')
  const [total, setTotal] = useState('')
  const [includes, setIncludes] = useState<Record<Include, boolean>>({
    includes_tax: true, includes_shipping: false, after_returns: true, after_discounts: true,
    includes_other: false,
  })
  const [asked, setAsked] = useState<ReconciliationQuery | null>(null)
  const [wrong, setWrong] = useState(false)

  const dated = from !== '' && to !== '' && from <= to
  const sales = useQuery({
    queryKey: ['indicators', company.id, { from, to }, 'previous', undefined],
    queryFn: () => api.getIndicators(company.id, { from, to }),
    enabled: dated,
  })
  const currencies = sales.data?.current.by_currency.map((c) => c.currency) ?? []
  const currency = currencies.includes(chosen) ? chosen : currencies[0] ?? ''

  const result = useQuery({
    queryKey: ['reconciliation', company.id, asked],
    queryFn: () => api.reconcile(company.id, asked!),
    enabled: asked !== null,
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    const amount = parseTotal(total)
    setWrong(amount === null)
    setAsked(amount === null ? null
      : { date_from: from, date_to: to, currency, total: amount, ...includes })
  }

  // Lo escrito después de calcular no cambia el resultado que se ve: se quita.
  const change = () => setAsked(null)

  return (
    <>
      <header className="page-header">
        <h1>Cuadrar con tu programa</h1>
        <p className="muted">
          Escribe el total que da el programa de tu tienda y verás por qué no coincide con las ventas
          netas de InsightFlow. Lo que escribas no se guarda.
        </p>
      </header>
      <div className="stack">
        <form className="card stack" onSubmit={submit}>
          <div className="reconciliation-fields">
            <div className="field">
              <label htmlFor="rec-from">Desde</label>
              <input id="rec-from" type="date" className="input" required value={from}
                     onChange={(e) => { setFrom(e.target.value); change() }} />
            </div>
            <div className="field">
              <label htmlFor="rec-to">Hasta</label>
              <input id="rec-to" type="date" className="input" required value={to} min={from}
                     onChange={(e) => { setTo(e.target.value); change() }} />
            </div>
            <div className="field">
              <label htmlFor="rec-total">Total que da tu programa</label>
              <input id="rec-total" className="input" inputMode="decimal" required placeholder="12.345,67"
                     value={total} onChange={(e) => { setTotal(e.target.value); change() }} />
            </div>
            <div className="field">
              <label htmlFor="rec-currency">Moneda</label>
              <select id="rec-currency" className="select" value={currency} disabled={currencies.length === 0}
                      onChange={(e) => { setCurrency(e.target.value); change() }}>
                {currencies.length === 0 && <option value="">Elige antes las fechas</option>}
                {currencies.map((code) => <option key={code} value={code}>{code}</option>)}
              </select>
            </div>
          </div>
          <fieldset className="reconciliation-includes">
            <legend>¿Qué incluye ese total?</legend>
            {INCLUDES.map(([key, label]) => (
              <label key={key}>
                <input type="checkbox" checked={includes[key]}
                       onChange={(e) => { setIncludes({ ...includes, [key]: e.target.checked }); change() }} />
                {label}
              </label>
            ))}
          </fieldset>
          {wrong && <p role="alert" className="alert">No se entiende el total. Escríbelo así: 12.345,67</p>}
          <ErrorMessage error={sales.error} />
          {sales.isSuccess && currencies.length === 0 && (
            <p className="notice">
              No hay ventas confirmadas entre esas fechas. <Link to={`/empresas/${company.id}/cargas`}>Ver las cargas</Link>
            </p>
          )}
          <div>
            <button type="submit" className="btn btn-primary" disabled={!dated || !currency}>Comparar</button>
          </div>
        </form>
        {result.isFetching && <p className="muted">Comparando…</p>}
        <ErrorMessage error={result.error} />
        {result.data && asked && <Result company={company} data={result.data} />}
      </div>
    </>
  )
}

function Result({ company, data }: { company: Company, data: Reconciliation }) {
  const money = (value: string) => formatAmount(value, data.currency)
  const signed = (value: string) => (value.startsWith('-') ? money(value) : `+${money(value)}`)
  const lines = (count: number) => (count === 1 ? '1 línea' : `${formatInteger(count)} líneas`)
  const base = `/empresas/${company.id}`
  const where = {
    returns: { to: `${base}/devoluciones`, text: 'Ver en «Devoluciones»' },
    discounts: { to: `${base}/devoluciones`, text: 'Ver los descuentos' },
    shipping: { to: `${base}/cargas`, text: 'Ver en las cargas' },
    other: { to: `${base}/cargas`, text: 'Ver en las cargas' },
    tax: { to: `${base}/cargas`, text: 'Ver las cargas' },
  }
  return (
    <>
      <section className="card stack" aria-labelledby="rec-result">
        <h2 id="rec-result">
          Del {formatDate(data.date_from)} al {formatDate(data.date_to)}
        </h2>
        <dl className="reconciliation-sum">
          <div>
            <dt>Ventas netas en InsightFlow</dt>
            <dd>{money(data.net_sales)}</dd>
          </div>
          {data.reasons.map((reason) => (
            <div key={reason.key}>
              <dt>
                {reason.label}
                <span className="muted small">{reason.explanation}</span>
                {reason.unknown_lines > 0 && (
                  <span className="muted small">
                    Hay {lines(reason.unknown_lines)} de las que no se sabe el importe: no van en la cifra.
                  </span>
                )}
                <Link to={where[reason.key].to} className="small touch-link">{where[reason.key].text}</Link>
              </dt>
              <dd>{reason.amount === null ? 'No se sabe' : signed(reason.amount)}</dd>
            </div>
          ))}
          <div className="reconciliation-line">
            <dt>Lo que debería decir tu programa</dt>
            <dd>{money(data.expected)}</dd>
          </div>
          <div>
            <dt>Lo que dice tu programa</dt>
            <dd>{money(data.total)}</dd>
          </div>
          <div className="reconciliation-line">
            <dt>Sin explicar</dt>
            <dd>{money(data.unexplained)}</dd>
          </div>
        </dl>
        <p role="status" className="notice">
          {data.matches ? 'Cuadra: no queda nada sin explicar.'
            : data.unexplained.startsWith('-') ? 'Tu programa dice menos de lo que se puede explicar.'
              : 'Tu programa dice más de lo que se puede explicar.'}
        </p>
      </section>

      {data.checks.length > 0 && (
        <section className="card stack" aria-labelledby="rec-checks">
          <div>
            <h2 id="rec-checks">{data.matches ? 'Conviene revisarlo' : 'Puede explicar lo que falta'}</h2>
            <p className="muted small">No es seguro, así que no se ha restado de la diferencia.</p>
          </div>
          <ul className="reconciliation-checks">
            {data.checks.map((check) => (
              <li key={check.key}>
                <strong>{check.label}</strong>
                <span>
                  {check.key === 'processing'
                    ? (check.lines === 1 ? '1 archivo' : `${formatInteger(check.lines)} archivos`)
                    : check.key === 'errors'
                      ? (check.lines === 1 ? '1 fila' : `${formatInteger(check.lines)} filas`)
                      : lines(check.lines)}
                  {check.amount !== null && <> · {money(check.amount)}</>}
                </span>
                <span className="muted small">{check.explanation}</span>
                {check.batches.map((batch) => (
                  <Link key={batch.batch_id} to={`${base}/cargas/${batch.batch_id}`} className="small touch-link">
                    {batch.source_filename}
                  </Link>
                ))}
                {check.key === 'processing' && <Link to={`${base}/cargas`} className="small touch-link">Ver las cargas</Link>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {data.hints.length > 0 && (
        <section className="card stack" aria-labelledby="rec-hints">
          <h2 id="rec-hints">Qué revisar</h2>
          <ul>{data.hints.map((hint) => <li key={hint}>{hint}</li>)}</ul>
        </section>
      )}
    </>
  )
}
