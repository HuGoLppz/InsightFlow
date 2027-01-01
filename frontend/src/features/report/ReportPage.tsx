/**
 * El informe mensual (D90): una o dos hojas A4 que el navegador imprime o guarda como PDF.
 * No calcula nada: reúne lo que ya dan los demás análisis. Sin identificadores de clientes,
 * porque el informe se comparte. El mes va en la dirección (?mes=2026-11).
 */

import { useIsFetching, useQuery } from '@tanstack/react-query'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, IndicatorSummary } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ChoiceMenu, ControlBar, PrintButton } from '../../components/ControlBar'
import { ErrorMessage } from '../../components/ErrorMessage'
import { formatAmount, formatDate, formatMoney, formatPercent } from '../../format'
import { canImport } from '../../permissions'
import { monthName } from '../targets/months'
import { addMonths, defaultMonth, monthDays, monthsBetween } from './month'
import { ReportMailCard } from './ReportMailCard'
import { Countries, Customers, Evolution, Figures, Products } from './ReportSections'
import { noteDates } from '../notes/noteDates'
import './Report.css'
import { t, tx } from '../../i18n'

export function ReportPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({ queryKey: ['coverage', company.id], queryFn: () => api.getCoverage(company.id) })
  const first = coverage.data?.first_day
  const last = coverage.data?.last_day

  return (
    <div className="report-page">
      <PageHeader title={t('Informe del mes')} className="no-print">
        <p>{t('Las cifras de un mes en una hoja, para imprimirla o guardarla como PDF.')}</p>
      </PageHeader>
      {coverage.isPending && <Loading shape="page" />}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (first && last
        ? <Report company={company} first={first} last={last} />
        : (
          <div className="card empty-state">
            <h2>{t('Aún no hay ventas confirmadas')}</h2>
            <p className="muted">{t('No hay nada que resumir hasta que se importe y se confirme un archivo de ventas.')}</p>
            {canImport(company) && (
              <Link to={`/empresas/${company.id}/datos/importar`} className="btn btn-primary">{t('Importar un archivo')}</Link>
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
  // Como «Hoy», con el mismo mes del año anterior, si entonces ya había datos de todo él (D145).
  const lastYear = monthDays(addMonths(month, -12))
  const withYear = first <= lastYear.from
  const byYear = useQuery({
    queryKey: ['report-summary', company.id, month, 'year'],
    queryFn: () => api.getIndicators(company.id, period, 'custom', lastYear),
    enabled: withYear,
  })
  const progress = useQuery({
    queryKey: ['target-progress', company.id, month],
    queryFn: () => api.getTargetProgress(company.id, period.from),
  })
  const [readyMonth, setReadyMonth] = useState<string | null>(null)
  const ready = readyMonth === month
  const settled = !summary.isPending && !(withYear && byYear.isPending) && !progress.isPending && fetching === 0
  useEffect(() => {
    if (ready || !settled) return
    // Las partes del informe piden lo suyo al montarse: un momento más y ya se nota.
    const wait = setTimeout(() => setReadyMonth(month), 60)
    return () => clearTimeout(wait)
  }, [ready, settled, month])
  const currencies = summary.data?.current.by_currency.map((c) => c.currency) ?? []

  return (
    <>
      <ControlBar end={<PrintButton disabled={fetching > 0} />}>
        <ChoiceMenu title={t('Mes del informe')} value={month} onChoose={(mes) => setParams({ mes }, { replace: true })}
                    options={months.map((m) => ({ id: m, label: monthName(`${m}-01`) }))} />
      </ControlBar>
      {!ready && <Loading shape="page" />}
      {/* Se monta ya, para que pida sus datos, y se enseña entero: por partes, la hoja daría saltos. */}
      <article className="report card" hidden={!ready}>
        <header className="report-header">
          <p className="report-company">{company.name}</p>
          <h2 className="report-title">{t('Informe de {month}', { month: monthName(period.from) })}</h2>
          <p className="report-note">
            {t('Ventas confirmadas de todo el mes, por días de {timezone}.', { timezone: company.timezone })}
            {last < period.to && ` ${t('Mes incompleto: los datos llegan hasta el {date}.', { date: formatDate(last) })}`}
            {first > period.from && ` ${t('Mes incompleto: los datos empiezan el {date}.', { date: formatDate(first) })}`}
          </p>
        </header>
        <ErrorMessage error={summary.error ?? byYear.error ?? progress.error} />
        {summary.data && currencies.length === 0 && <p>{t('No hay ventas en este mes.')}</p>}
        {summary.data && currencies.map((currency) => {
          const goal = progress.data?.items.find((i) => i.currency === currency)
          return (
            <section key={currency} className="report-currency" aria-labelledby={`report-${currency}`}>
              <h2 id={`report-${currency}`}>{t('Ventas en {currency}', { currency })}</h2>
              <Answer against={withYear ? lastYear.from : before.from} currency={currency}
                      summary={withYear ? byYear.data : summary.data} />
              <Figures month={month} currency={currency} summary={summary.data} year={withYear ? byYear.data : undefined} />
              {goal && (
                <p className="report-goal">
                  <strong>{t('Objetivo del mes:')}</strong>{' '}
                  {Number(goal.remaining) > 0
                    ? t('{target}. Se ha llegado al {percent} del objetivo; faltan {amount}.', {
                      target: formatAmount(goal.target, currency), percent: formatPercent(goal.percent),
                      amount: formatAmount(goal.remaining, currency),
                    })
                    : Number(goal.excess) > 0
                      ? t('{target}. Se ha llegado al {percent} del objetivo; lo supera en {amount}.', {
                        target: formatAmount(goal.target, currency), percent: formatPercent(goal.percent),
                        amount: formatAmount(goal.excess, currency),
                      })
                      : t('{target}. Se ha llegado al {percent} del objetivo.', {
                        target: formatAmount(goal.target, currency), percent: formatPercent(goal.percent),
                      })}
                </p>
              )}
              <Evolution company={company} month={month} currency={currency} first={first} last={last} />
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
          {t('Ventas netas: ventas menos anulaciones, devoluciones y descuentos; sin envíos ni comisiones. Cada moneda va aparte. La variación compara con meses enteros.')}
        </footer>
      </article>

      <ReportMailCard company={company} />
    </>
  )
}

/** «248.962 € de ventas netas, un 6,1 % más que en noviembre de 2026.» */
function Answer({ against, currency, summary }: { against: string, currency: string, summary: IndicatorSummary | undefined }) {
  if (!summary) return null
  const sales = summary.current.by_currency.find((c) => c.currency === currency)?.net_sales
  const change = summary.changes?.find((c) => c.currency === currency)?.net_sales
  if (!sales?.available || sales.value === null) return null
  const amount = formatMoney(String(sales.value), currency)
  const b = (text: ReactNode) => <strong>{text}</strong>
  // La dirección es la de la cifra redondeada que se ve.
  const rounded = change?.available && change.value !== null ? Math.round(Number(change.value) * 10) : null
  const other = monthName(against)
  const percent = formatPercent(String(change?.value ?? '').replace('-', ''))
  return (
    <p className="report-answer">
      {rounded === null ? tx('<b>{amount}</b> de ventas netas.', { amount, b })
        : rounded === 0 ? tx('<b>{amount}</b> de ventas netas, lo mismo que en {month}.', { amount, month: other, b })
          : rounded > 0 ? tx('<b>{amount}</b> de ventas netas, un {percent} más que en {month}.', { amount, percent, month: other, b })
            : tx('<b>{amount}</b> de ventas netas, un {percent} menos que en {month}.', { amount, percent, month: other, b })}
    </p>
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
      <h2 id="report-notes">{t('Notas del mes')}</h2>
      <ul>
        {notes.data.map((note) => <li key={note.id}><strong>{noteDates(note)}:</strong> {note.text}</li>)}
      </ul>
    </section>
  )
}
