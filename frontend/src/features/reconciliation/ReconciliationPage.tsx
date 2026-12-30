/**
 * Cuadrar con tu programa (D91): se escribe el total que da el programa de la tienda y se ve
 * en qué se diferencia de las ventas netas. Las cifras las calcula la API; aquí solo se enseñan.
 */

import { useQuery } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, Reconciliation, ReconciliationQuery } from '../../api/types'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate } from '../../format'
import { bucketEnd, type Period } from '../panel/period'
import { useCoverage } from '../today/useToday'
import { parseTotal } from './parseTotal'
import './Reconciliation.css'
import { t, options, tn, tx } from '../../i18n'

const INCLUDES = options([
  { key: 'includes_tax' as const, label: 'Lleva los impuestos (IVA)' },
  { key: 'includes_shipping' as const, label: 'Suma los gastos de envío' },
  { key: 'after_returns' as const, label: 'Ya tiene restadas las devoluciones y anulaciones' },
  { key: 'after_discounts' as const, label: 'Ya tiene restados los descuentos' },
  { key: 'includes_other' as const, label: 'Suma otros cargos (comisiones, ajustes o líneas sin clasificar)' },
], 'label')

type Include = (typeof INCLUDES)[number]['key']

function lastWholeMonth(coverage: { first_day: string | null, last_day: string | null } | undefined): Period | null {
  if (!coverage?.first_day || !coverage.last_day) return null
  const { first_day: first, last_day: last } = coverage
  const start = `${last.slice(0, 7)}-01`
  if (last === bucketEnd(start, 'month')) return { from: start, to: last }
  const [year, month] = last.split('-').map(Number)
  const before = new Date(Date.UTC(year, month - 2, 1)).toISOString().slice(0, 10)
  return before >= `${first.slice(0, 7)}-01` ? { from: before, to: bucketEnd(before, 'month') } : null
}

const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/

export function ReconciliationPage({ company }: { company: Company }) {
  const api = useApi()
  const [params] = useSearchParams()
  const given = (name: string) => (ISO_DAY.test(params.get(name) ?? '') ? params.get(name)! : '')
  const [typedFrom, setFrom] = useState<string | null>(given('desde') || null)
  const [typedTo, setTo] = useState<string | null>(given('hasta') || null)
  // De entrada, el último mes entero con ventas: es lo que más se cuadra (D135).
  const coverage = useCoverage(company)
  const month = lastWholeMonth(coverage.data)
  const from = typedFrom ?? month?.from ?? ''
  const to = typedTo ?? month?.to ?? ''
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
      <PageHeader title={t('Cuadrar con tu programa')}>
        <p>
          {t('Escribe el total que da el programa de tu tienda y verás por qué no coincide con las ventas netas de InsightFlow. Lo que escribas no se guarda.')}
        </p>
      </PageHeader>
      <div className="stack">
        <form className="card stack" onSubmit={submit}>
          <div className="reconciliation-fields">
            <div className="field">
              <label htmlFor="rec-from">{t('Desde')}</label>
              <input id="rec-from" type="date" className="input" required value={from}
                     onChange={(e) => { setFrom(e.target.value); change() }} />
            </div>
            <div className="field">
              <label htmlFor="rec-to">{t('Hasta')}</label>
              <input id="rec-to" type="date" className="input" required value={to} min={from}
                     onChange={(e) => { setTo(e.target.value); change() }} />
            </div>
            <div className="field">
              <label htmlFor="rec-total">{t('Total que da tu programa')}</label>
              <input id="rec-total" className="input" inputMode="decimal" required placeholder="12.345,67"
                     value={total} onChange={(e) => { setTotal(e.target.value); change() }} />
            </div>
            <div className="field">
              <label htmlFor="rec-currency">{t('Moneda')}</label>
              <select id="rec-currency" className="select" value={currency} disabled={currencies.length === 0}
                      onChange={(e) => { setCurrency(e.target.value); change() }}>
                {currencies.length === 0 && <option value="">{t('Elige antes las fechas')}</option>}
                {currencies.map((code) => <option key={code} value={code}>{code}</option>)}
              </select>
            </div>
          </div>
          <fieldset className="reconciliation-includes">
            <legend>{t('¿Qué incluye ese total?')}</legend>
            {INCLUDES.map(({ key, label }) => (
              <label key={key}>
                <input type="checkbox" checked={includes[key]}
                       onChange={(e) => { setIncludes({ ...includes, [key]: e.target.checked }); change() }} />
                {label}
              </label>
            ))}
          </fieldset>
          {wrong && <p role="alert" className="alert">{t('No se entiende el total. Escríbelo así: 12.345,67')}</p>}
          <ErrorMessage error={sales.error} />
          {sales.isSuccess && currencies.length === 0 && (
            <p className="notice">
              {tx('No hay ventas confirmadas entre esas fechas. <a>Ver las cargas</a>',
                  { a: (text) => <Link to={`/empresas/${company.id}/datos/cargas`}>{text}</Link> })}
            </p>
          )}
          <div className="row">
            <button type="submit" className="btn btn-primary" disabled={!dated || !currency}>{t('Comparar')}</button>
            {!dated && <span className="muted">{t('Elige antes las fechas')}</span>}
          </div>
        </form>
        {result.isFetching && <p className="muted">{t('Comparando…')}</p>}
        <ErrorMessage error={result.error} />
        {result.data && asked && <Result company={company} data={result.data} />}
      </div>
    </>
  )
}

function Result({ company, data }: { company: Company, data: Reconciliation }) {
  const money = (value: string) => formatAmount(value, data.currency)
  const signed = (value: string) => (value.startsWith('-') ? money(value) : `+${money(value)}`)
  const lines = (count: number) => tn('{n} línea', '{n} líneas', { n: count })
  const base = `/empresas/${company.id}`
  const where = {
    returns: { to: `${base}/ventas/devoluciones`, text: t('Ver en «Devoluciones»') },
    discounts: { to: `${base}/ventas/devoluciones`, text: t('Ver los descuentos') },
    shipping: { to: `${base}/datos/cargas`, text: t('Ver en las cargas') },
    other: { to: `${base}/datos/cargas`, text: t('Ver en las cargas') },
    tax: { to: `${base}/datos/cargas`, text: t('Ver las cargas') },
  }
  return (
    <>
      <section className="card stack" aria-labelledby="rec-result">
        <h2 id="rec-result">
          {t('Del {from} al {to}', { from: formatDate(data.date_from), to: formatDate(data.date_to) })}
        </h2>
        {/* Primero la respuesta; después, la cuenta. */}
        <div role="status" className="reconciliation-answer">
          {!data.matches && (
            <p className="reconciliation-gap">{t('{amount} sin explicar', { amount: money(data.unexplained.replace(/^-/, '')) })}</p>
          )}
          <p className={data.matches ? 'reconciliation-gap' : undefined}>
            {data.matches ? t('Cuadra: no queda nada sin explicar.')
              : data.unexplained.startsWith('-') ? t('Tu programa dice menos de lo que se puede explicar.')
                : t('Tu programa dice más de lo que se puede explicar.')}
          </p>
        </div>
        <dl className="reconciliation-sum">
          <div>
            <dt>{t('Ventas netas en InsightFlow')}</dt>
            <dd>{money(data.net_sales)}</dd>
          </div>
          {data.reasons.map((reason) => (
            <div key={reason.key}>
              <dt>
                {reason.label}
                <span className="muted small">{reason.explanation}</span>
                {reason.unknown_lines > 0 && (
                  <span className="muted small">
                    {tn('Hay {n} línea de las que no se sabe el importe: no van en la cifra.',
                        'Hay {n} líneas de las que no se sabe el importe: no van en la cifra.',
                        { n: reason.unknown_lines })}
                  </span>
                )}
                <Link to={where[reason.key].to} className="small touch-link">{where[reason.key].text}</Link>
              </dt>
              <dd>{reason.amount === null ? t('No se sabe') : signed(reason.amount)}</dd>
            </div>
          ))}
          <div className="reconciliation-line">
            <dt>{t('Lo que debería decir tu programa')}</dt>
            <dd>{money(data.expected)}</dd>
          </div>
          <div>
            <dt>{t('Lo que dice tu programa')}</dt>
            <dd>{money(data.total)}</dd>
          </div>
          <div className="reconciliation-line">
            <dt>{t('Sin explicar')}</dt>
            <dd>{money(data.unexplained)}</dd>
          </div>
        </dl>
      </section>

      {data.checks.length > 0 && (
        <section className="card stack" aria-labelledby="rec-checks">
          <div>
            <h2 id="rec-checks">{data.matches ? t('Conviene revisarlo') : t('Puede explicar lo que falta')}</h2>
            <p className="muted small">{t('No es seguro, así que no se ha restado de la diferencia.')}</p>
          </div>
          <ul className="reconciliation-checks">
            {data.checks.map((check) => (
              <li key={check.key}>
                <strong>{check.label}</strong>
                <span>
                  {check.key === 'processing'
                    ? tn('{n} archivo', '{n} archivos', { n: check.lines })
                    : check.key === 'errors'
                      ? tn('{n} fila', '{n} filas', { n: check.lines })
                      : lines(check.lines)}
                  {check.amount !== null && <> · {money(check.amount)}</>}
                </span>
                <span className="muted small">{check.explanation}</span>
                {check.batches.map((batch) => (
                  <Link key={batch.batch_id} to={`${base}/datos/cargas/${batch.batch_id}`} className="small touch-link">
                    {batch.source_filename}
                  </Link>
                ))}
                {check.key === 'processing' && <Link to={`${base}/datos/cargas`} className="small touch-link">{t('Ver las cargas')}</Link>}
              </li>
            ))}
          </ul>
        </section>
      )}

      {data.hints.length > 0 && (
        <section className="card stack" aria-labelledby="rec-hints">
          <h2 id="rec-hints">{t('Qué revisar')}</h2>
          <ul className="reconciliation-hints">{data.hints.map((hint) => <li key={hint}>{hint}</li>)}</ul>
        </section>
      )}
    </>
  )
}
