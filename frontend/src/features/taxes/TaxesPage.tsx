/**
 * Pantalla «Impuestos» (D101): base, impuesto y total por mes o trimestre, país y tipo, para
 * la gestoría. Se descarga y se imprime. Lo que se ve va en la dirección (?ano=, ?tramo=, ?por=).
 *
 * Todas las cifras llegan sumadas de la API. Las ventas sin impuesto indicado van en su propia
 * tabla: no son un 0 % ni una base.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CurrencyTaxes, PeriodTaxes } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { ChoiceMenu, ControlBar, PrintButton } from '../../components/ControlBar'
import { ChevronDownIcon } from '../../components/icons'
import { SegmentedField } from '../../components/SegmentedField'
import { useScreen } from '../../components/useScreen'
import { currencySign, formatAmount, formatCountry, formatDate, formatQuantity } from '../../format'
import { PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { PlaceMenu } from '../panel/FilterBar'
import { NoSales } from '../panel/NoSales'
import { isPart, partDays, partName, PARTS, periodName, WHOLE_YEAR, yearsBetween, type TaxGranularity } from './taxPeriod'
import '../report/Report.css'
import './Taxes.css'
import { t, options, tx } from '../../i18n'

const GROUPINGS = options([{ id: 'mes' as const, label: 'Mes' }, { id: 'trimestre' as const, label: 'Trimestre' }], 'label')

export function TaxesPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({ queryKey: ['coverage', company.id], queryFn: () => api.getCoverage(company.id) })
  const first = coverage.data?.first_day
  const last = coverage.data?.last_day

  return (
    <div className="report-page">
      <PageHeader title={t('Impuestos')} className="no-print">
        <p>
          {t('Un resumen de las ventas de {name} para tu gestoría. Es una ayuda, no una declaración de impuestos.',
             { name: company.name })}
        </p>
      </PageHeader>
      {coverage.isPending && <Loading shape="page" />}
      {coverage.isError && <ErrorMessage error={coverage.error} />}
      {coverage.data && (first && last
        ? <Taxes company={company} first={first} last={last} />
        : <NoSales company={company} />)}
    </div>
  )
}

function Taxes({ company, first, last }: { company: Company, first: string, last: string }) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const [place, setPlace] = usePlace()
  const years = yearsBetween(first, last)
  const askedYear = params.get('ano')
  const askedPart = params.get('tramo')
  const year = askedYear && years.includes(askedYear) ? askedYear : years[0]
  const part = isPart(askedPart) ? askedPart : WHOLE_YEAR
  // De un solo mes no hay trimestres que enseñar.
  const oneMonth = part !== WHOLE_YEAR && !part.startsWith('t')
  const granularity: TaxGranularity = params.get('por') === 'trimestre' && !oneMonth ? 'quarter' : 'month'
  const scope: Scope = { ...partDays(year, part), ...place }
  const taxes = useQuery({
    queryKey: ['taxes', company.id, scope, granularity],
    queryFn: () => api.getTaxes(company.id, scope, granularity),
    placeholderData: keepPreviousData,
  })
  const data = taxes.data
  const blocks = data?.by_currency ?? []

  const phone = useScreen() === 'phone'

  function choose(name: string, value: string) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set(name, value)
      return next
    }, { replace: true })
  }

  return (
    <>
      <ControlBar>
        <ChoiceMenu title={t('Año')} value={year} options={years.map((y) => ({ id: y, label: y }))}
                    onChoose={(y) => choose('ano', y)} />
        <ChoiceMenu title={t('Periodo')} value={part} options={[{ id: WHOLE_YEAR, label: t('Todo el año') }]}
                    groups={[{ label: t('Trimestres'), options: PARTS.quarters }, { label: t('Meses'), options: PARTS.months }]}
                    onChoose={(id) => choose('tramo', id)} />
        <PlaceMenu company={company} period={scope} place={[place, setPlace]} phone={phone} />
      </ControlBar>
      <div className="view-row tax-view no-print">
        {!oneMonth && (
          <SegmentedField label={t('Agrupar por')} options={GROUPINGS} value={granularity === 'month' ? 'mes' : 'trimestre'}
                          onChange={(id) => choose('por', id)} />
        )}
        <PrintButton disabled={taxes.isFetching || blocks.length === 0} />
      </div>
      <ErrorMessage error={taxes.error} />
      {taxes.isPending && <Loading shape="page" text={t('Sumando los impuestos…')} />}
      {data && (
        <article className="report card" aria-busy={taxes.isFetching}>
          <header className="report-header">
            <p className="report-company">{company.name}</p>
            <h2 className="tax-title">{t('Resumen de impuestos: {part}', { part: partName(year, part) })}</h2>
            <p className="report-note">
              {t('Ventas confirmadas del {from} al {to}, por días de {timezone}.',
                 { from: formatDate(data.date_from), to: formatDate(data.date_to), timezone: data.timezone })}
              <PlaceSummary company={company} period={scope} place={place} />
              {last < data.date_to && ` ${t('Los datos llegan hasta el {date}.', { date: formatDate(last) })}`}
              {first > data.date_from && ` ${t('Los datos empiezan el {date}.', { date: formatDate(first) })}`}
            </p>
            <p className="report-note">
              {t('Es una ayuda para la gestoría, no una declaración de impuestos. Solo tiene lo que se ha importado en InsightFlow.')}
            </p>
          </header>
          {blocks.length === 0 && <p>{noSalesMessage(place)}</p>}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} scope={scope} block={block}
                           granularity={data.granularity as TaxGranularity} />
          ))}
          {blocks.length > 0 && (
            <footer className="report-note">
              {Object.entries(data.definitions).map(([key, text]) => {
                const name = definitionName(key)
                return <p key={key}>{name && <strong>{name}: </strong>}{text}</p>
              })}
            </footer>
          )}
        </article>
      )}
    </>
  )
}

// Las filas que se ven de entrada de las ventas sin impuesto. En papel salen todas.
const FEW = 8

function CurrencyBlock({ company, scope, block, granularity }: {
  company: Company, scope: Scope, block: CurrencyTaxes, granularity: TaxGranularity,
}) {
  const { currency } = block
  const id = `taxes-${currency}`
  const taxed = block.rates.length > 0
  const untaxed = block.periods.filter((period) => period.untaxed_rows.length > 0)
  const [allUntaxed, setAllUntaxed] = useState(false)
  const untaxedRows = untaxed.flatMap((period) => period.untaxed_rows.map((row) => ({ start: period.start, row })))

  return (
    <section aria-labelledby={id}>
      <h2 id={id}>{t('Impuestos en {currency}', { currency })}</h2>
      {taxed && (
        <p className="report-answer">
          {tx('<b>{tax}</b> de impuesto, sobre una base de {base}.', {
            tax: formatAmount(block.tax, currency), base: formatAmount(block.base, currency),
            b: (text) => <strong>{text}</strong>,
          })}
        </p>
      )}
      <div className="no-print">
        <ExportButtons company={company} table="taxes" what={t('impuestos en {currency}', { currency })} scope={scope}
                       currency={currency} query={{ granularity }} />
      </div>
      {taxed && (
        <>
          <h3>{t('Por tipo de impuesto')}</h3>
          <div className="table-wrap">
            <table className="table table-records tax-table">
              <caption className="visually-hidden">{t('Impuestos por tipo en {currency}', { currency })}</caption>
              <thead>
                <tr>
                  <th scope="col">{t('Tipo@@de impuesto')}</th>
                  <th scope="col" className="num">{t('Base')}</th>
                  <th scope="col" className="num">{t('Impuesto')}</th>
                  <th scope="col" className="num">{t('Total')}</th>
                </tr>
              </thead>
              <tbody>
                {block.rates.map((row) => (
                  <tr key={row.rate ?? 'none'}>
                    <th scope="row" className="cell-title">{rateName(row.rate)}</th>
                    <Figures figures={row} currency={currency} />
                  </tr>
                ))}
                <tr className="tax-sum">
                  <th scope="row" className="cell-title">{t('Suma')}</th>
                  <Figures figures={block} currency={currency} />
                </tr>
              </tbody>
            </table>
          </div>
        </>
      )}
      <dl className="tax-check">
        <div><dt>{t('Base con impuesto indicado')}</dt><dd className="num">{formatAmount(block.base, currency)}</dd></div>
        <div><dt>{t('Ventas sin impuesto indicado')}</dt><dd className="num">{formatAmount(block.untaxed, currency)}</dd></div>
        <div className="tax-sum">
          <dt>{t('Ventas netas, las mismas que en «Hoy»')}</dt><dd className="num">{formatAmount(block.net_sales, currency)}</dd>
        </div>
      </dl>
      <Shipping block={block} />
      {taxed && (
        <>
          <h3>{granularity === 'month' ? t('Por mes, país y tipo') : t('Por trimestre, país y tipo')}</h3>
          <div className="table-wrap">
            <table className="table table-records tax-table">
              <caption className="visually-hidden">{t('Impuestos por periodo, país y tipo en {currency}', { currency })}</caption>
              <thead>
                <tr>
                  <th scope="col">{t('País')}</th>
                  <th scope="col">{t('Tipo@@de impuesto')}</th>
                  <th scope="col" className="num">{t('Base')}</th>
                  <th scope="col" className="num">{t('Impuesto')}</th>
                  <th scope="col" className="num">{t('Total')}</th>
                </tr>
              </thead>
              {block.periods.filter((period) => period.rows.length > 0).map((period) => (
                <PeriodRows key={period.start} period={period} granularity={granularity} currency={currency} />
              ))}
            </table>
          </div>
        </>
      )}
      {untaxed.length > 0 && (
        <>
          <h3>{t('Sin impuesto indicado')}</h3>
          <p>
            {t('El archivo no dice qué impuesto llevan estas ventas. No son ventas al 0 %, y su importe puede llevar el impuesto dentro: revísalas con tu gestoría.')}
          </p>
          <div className="table-wrap">
            <table className="table table-records tax-table">
              <caption className="visually-hidden">{t('Ventas sin impuesto indicado en {currency}', { currency })}</caption>
              <thead>
                <tr>
                  <th scope="col">{t('Periodo')}</th>
                  <th scope="col">{t('País')}</th>
                  <th scope="col" className="num">{t('Importe')}</th>
                </tr>
              </thead>
              <tbody>
                {untaxedRows.map(({ start, row }, index) => (
                  <tr key={`${start} ${row.country_key}`} className={index >= FEW && !allUntaxed ? 'only-print' : undefined}>
                    <th scope="row" className="cell-title">{periodName(start, granularity)}</th>
                    <td data-label={t('País')}>{formatCountry(row)}</td>
                    <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(row.net_sales)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {untaxedRows.length > FEW && !allUntaxed && (
            <button type="button" className="btn btn-secondary no-print" onClick={() => setAllUntaxed(true)}>{t('Ver todas')}</button>
          )}
        </>
      )}
    </section>
  )
}

/** El total de cada periodo y, al pulsarlo, por país y tipo. En papel sale siempre todo. */
function PeriodRows({ period, granularity, currency }: {
  period: PeriodTaxes, granularity: TaxGranularity, currency: string,
}) {
  const [open, setOpen] = useState(false)
  return (
    <tbody>
      <tr className="tax-period">
        <th scope="rowgroup" colSpan={2} className="cell-title">
          <button type="button" className="tax-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
            <ChevronDownIcon />{periodName(period.start, granularity)}
          </button>
        </th>
        <Figures figures={period} currency={currency} />
      </tr>
      {period.rows.map((row) => (
        <tr key={`${row.country_key} ${row.rate ?? 'none'}`} className={open ? undefined : 'only-print'}>
          <th scope="row" className="cell-title">{formatCountry(row)}</th>
          <td className="nowrap" data-label={t('Tipo@@de impuesto')}>{rateName(row.rate)}</td>
          <Figures figures={row} currency={currency} />
        </tr>
      ))}
    </tbody>
  )
}

function Figures({ figures, currency }: { figures: { base: string, tax: string, total: string }, currency: string }) {
  return (
    <>
      <td className="num" data-label={t('Base')}>{formatAmount(figures.base)}</td>
      <td className="num cell-main" data-unit={currencySign(currency)}>{formatAmount(figures.tax)}</td>
      <td className="num" data-label={t('Total')}>{formatAmount(figures.total)}</td>
    </>
  )
}

/** Los envíos no son ventas netas (D1), pero la gestoría tiene que saber que existen. */
function Shipping({ block }: { block: CurrencyTaxes }) {
  if (Number(block.shipping) === 0) return null
  const amount = formatAmount(block.shipping, block.currency)
  return (
    <p>
      {block.shipping_tax === null
        ? t('Aparte hay {amount} de envíos, que no están en estas cifras. No se sabe el impuesto de todos ellos.', { amount })
        : t('Aparte hay {amount} de envíos sin impuestos, con {tax} de impuesto. No están en estas cifras.',
            { amount, tax: formatAmount(block.shipping_tax, block.currency) })}
    </p>
  )
}

/** De qué habla cada nota: por sí solas no lo dicen todas. */
function definitionName(key: string): string | undefined {
  return ({ base: t('Base'), tax: t('Impuesto'), rate: t('Tipo'), untaxed: t('Sin impuesto indicado'), country: t('País'), shipping: t('Envíos y otros cargos') } as Record<string, string>)[key]
}

function rateName(rate: string | null): string {
  return rate === null ? t('Sin tipo') : t('{rate}\u00a0%', { rate: formatQuantity(rate) })
}
