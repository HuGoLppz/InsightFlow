/**
 * Pantalla «Impuestos» (D101): base, impuesto y total por mes o trimestre, país y tipo, para
 * la gestoría. Se descarga y se imprime. Lo que se ve va en la dirección (?ano=, ?tramo=, ?por=).
 *
 * Todas las cifras llegan sumadas de la API. Las ventas sin impuesto indicado van en su propia
 * tabla: no son un 0 % ni una base.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, CurrencyTaxes, PeriodTaxes } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ExportButtons } from '../../components/ExportButtons'
import { ChevronDownIcon, FilterIcon } from '../../components/icons'
import { SegmentedField } from '../../components/SegmentedField'
import { useScreen } from '../../components/useScreen'
import { formatAmount, formatCountry, formatDate, formatQuantity } from '../../format'
import { PlaceFilter, PlaceSummary } from '../geography/PlaceFilter'
import { noSalesMessage, usePlace, type Scope } from '../geography/usePlace'
import { NoSales } from '../panel/PanelPage'
import { isPart, partDays, partName, PARTS, periodName, WHOLE_YEAR, yearsBetween, type TaxGranularity } from './taxPeriod'
import '../panel/FilterBar.css'
import '../report/Report.css'
import './Taxes.css'

const GROUPINGS = [{ id: 'mes', label: 'Mes' }, { id: 'trimestre', label: 'Trimestre' }] as const

export function TaxesPage({ company }: { company: Company }) {
  const api = useApi()
  const coverage = useQuery({ queryKey: ['coverage', company.id], queryFn: () => api.getCoverage(company.id) })
  const first = coverage.data?.first_day
  const last = coverage.data?.last_day

  return (
    <div className="report-page">
      <header className="page-header no-print">
        <h1>Impuestos</h1>
        <p className="muted">
          Un resumen de las ventas de {company.name} para tu gestoría. Es una ayuda, no una declaración de
          impuestos.
        </p>
      </header>
      {coverage.isPending && <p className="muted">Cargando…</p>}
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

  // En un móvil, los filtros ocuparían la primera pantalla entera (T51).
  const phone = useScreen() === 'phone'
  const placeFilter = <PlaceFilter company={company} period={scope} value={place} onChange={setPlace} />

  function choose(name: string, value: string) {
    setParams((old) => {
      const next = new URLSearchParams(old)
      next.set(name, value)
      return next
    }, { replace: true })
  }

  return (
    <>
      <div className="card report-controls no-print">
        <div className="field">
          <label htmlFor="tax-year">Año</label>
          <select id="tax-year" className="select" value={year} onChange={(e) => choose('ano', e.target.value)}>
            {years.map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="tax-part">Periodo</label>
          <select id="tax-part" className="select" value={part} onChange={(e) => choose('tramo', e.target.value)}>
            <option value={WHOLE_YEAR}>Todo el año</option>
            <optgroup label="Trimestres">
              {PARTS.quarters.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
            </optgroup>
            <optgroup label="Meses">
              {PARTS.months.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
            </optgroup>
          </select>
        </div>
        {!oneMonth && (
          <SegmentedField label="Agrupar por" options={GROUPINGS} value={granularity === 'month' ? 'mes' : 'trimestre'}
                          onChange={(id) => choose('por', id)} />
        )}
        {phone
          ? (
            <details className="filter-more tax-filters">
              <summary><FilterIcon />Más filtros<ChevronDownIcon /></summary>
              <div className="filter-more-body">{placeFilter}</div>
            </details>
          )
          : placeFilter}
        <button type="button" className="btn btn-primary" disabled={taxes.isFetching || blocks.length === 0}
                onClick={() => window.print()}>
          Imprimir o guardar como PDF
        </button>
      </div>
      <ErrorMessage error={taxes.error} />
      {taxes.isPending && <p className="muted">Sumando los impuestos…</p>}
      {data && (
        <article className="report card" aria-busy={taxes.isFetching}>
          <header className="report-header">
            <p className="report-company">{company.name}</p>
            <h2 className="tax-title">Resumen de impuestos: {partName(year, part)}</h2>
            <p className="report-note">
              Ventas confirmadas del {formatDate(data.date_from)} al {formatDate(data.date_to)}, por días
              de {data.timezone}.
              <PlaceSummary company={company} period={scope} place={place} />
              {last < data.date_to && ` Los datos llegan hasta el ${formatDate(last)}.`}
              {first > data.date_from && ` Los datos empiezan el ${formatDate(first)}.`}
            </p>
            <p className="report-note">
              Es una ayuda para la gestoría, no una declaración de impuestos. Solo tiene lo que se ha
              importado en InsightFlow.
            </p>
          </header>
          {blocks.length === 0 && <p>{noSalesMessage(place)}</p>}
          {blocks.map((block) => (
            <CurrencyBlock key={block.currency} company={company} scope={scope} block={block}
                           granularity={data.granularity as TaxGranularity} />
          ))}
          {blocks.length > 0 && (
            <footer className="report-note">
              {Object.values(data.definitions).map((text) => <p key={text}>{text}</p>)}
            </footer>
          )}
        </article>
      )}
    </>
  )
}

function CurrencyBlock({ company, scope, block, granularity }: {
  company: Company, scope: Scope, block: CurrencyTaxes, granularity: TaxGranularity,
}) {
  const { currency } = block
  const id = `taxes-${currency}`
  const taxed = block.rates.length > 0
  const untaxed = block.periods.filter((period) => period.untaxed_rows.length > 0)

  return (
    <section aria-labelledby={id}>
      <h2 id={id}>Impuestos en {currency}</h2>
      <div className="no-print">
        <ExportButtons company={company} table="taxes" what={`impuestos en ${currency}`} scope={scope}
                       currency={currency} query={{ granularity }} />
      </div>
      {taxed && (
        <>
          <h3>Por tipo de impuesto</h3>
          <div className="table-wrap">
            <table className="table table-records tax-table">
              <caption className="visually-hidden">Impuestos por tipo en {currency}</caption>
              <thead>
                <tr>
                  <th scope="col">Tipo</th>
                  <th scope="col" className="num">Base</th>
                  <th scope="col" className="num">Impuesto</th>
                  <th scope="col" className="num">Total</th>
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
                  <th scope="row" className="cell-title">Suma</th>
                  <Figures figures={block} currency={currency} />
                </tr>
              </tbody>
            </table>
          </div>
        </>
      )}
      <dl className="tax-check">
        <div><dt>Base con impuesto indicado</dt><dd className="num">{formatAmount(block.base, currency)}</dd></div>
        <div><dt>Ventas sin impuesto indicado</dt><dd className="num">{formatAmount(block.untaxed, currency)}</dd></div>
        <div className="tax-sum">
          <dt>Ventas netas, las mismas que en el panel</dt><dd className="num">{formatAmount(block.net_sales, currency)}</dd>
        </div>
      </dl>
      <Shipping block={block} />
      {taxed && (
        <>
          <h3>{granularity === 'month' ? 'Por mes, país y tipo' : 'Por trimestre, país y tipo'}</h3>
          <div className="table-wrap">
            <table className="table table-records tax-table">
              <caption className="visually-hidden">Impuestos por periodo, país y tipo en {currency}</caption>
              <thead>
                <tr>
                  <th scope="col">País</th>
                  <th scope="col">Tipo</th>
                  <th scope="col" className="num">Base</th>
                  <th scope="col" className="num">Impuesto</th>
                  <th scope="col" className="num">Total</th>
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
          <h3>Sin impuesto indicado</h3>
          <p>
            El archivo no dice qué impuesto llevan estas ventas. No son ventas al 0 %, y su importe puede
            llevar el impuesto dentro: revísalas con tu gestoría.
          </p>
          <div className="table-wrap">
            <table className="table table-records tax-table">
              <caption className="visually-hidden">Ventas sin impuesto indicado en {currency}</caption>
              <thead>
                <tr>
                  <th scope="col">Periodo</th>
                  <th scope="col">País</th>
                  <th scope="col" className="num">Importe</th>
                </tr>
              </thead>
              <tbody>
                {untaxed.flatMap((period) => period.untaxed_rows.map((row) => (
                  <tr key={`${period.start} ${row.country_key}`}>
                    <th scope="row" className="cell-title">{periodName(period.start, granularity)}</th>
                    <td data-label="País">{formatCountry(row)}</td>
                    <td className="num cell-main" data-unit={currency}>{formatAmount(row.net_sales)}</td>
                  </tr>
                )))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  )
}

function PeriodRows({ period, granularity, currency }: {
  period: PeriodTaxes, granularity: TaxGranularity, currency: string,
}) {
  return (
    <tbody>
      <tr className="tax-period">
        <th scope="rowgroup" colSpan={5} className="cell-title">{periodName(period.start, granularity)}</th>
      </tr>
      {period.rows.map((row) => (
        <tr key={`${row.country_key} ${row.rate ?? 'none'}`}>
          <th scope="row" className="cell-title">{formatCountry(row)}</th>
          <td className="nowrap" data-label="Tipo">{rateName(row.rate)}</td>
          <Figures figures={row} currency={currency} />
        </tr>
      ))}
      {period.rows.length > 1 && (
        <tr className="tax-sum">
          <th scope="row" className="cell-title">Suma</th>
          <td />
          <Figures figures={period} currency={currency} />
        </tr>
      )}
    </tbody>
  )
}

function Figures({ figures, currency }: { figures: { base: string, tax: string, total: string }, currency: string }) {
  return (
    <>
      <td className="num" data-label="Base">{formatAmount(figures.base)}</td>
      <td className="num cell-main" data-unit={currency}>{formatAmount(figures.tax)}</td>
      <td className="num" data-label="Total">{formatAmount(figures.total)}</td>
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
        ? `Aparte hay ${amount} de envíos, que no están en estas cifras. No se sabe el impuesto de todos ellos.`
        : `Aparte hay ${amount} de envíos sin impuestos, con ${formatAmount(block.shipping_tax, block.currency)} de impuesto. No están en estas cifras.`}
    </p>
  )
}

function rateName(rate: string | null): string {
  return rate === null ? 'Sin tipo' : `${formatQuantity(rate)}\u00a0%`
}
