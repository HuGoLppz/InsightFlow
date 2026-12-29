/** Un informe abierto: qué se ve, sus filtros, su tabla y lo que se puede hacer con él. */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useApi } from '../../api/context'
import type { ExportFormat, ReportQuery } from '../../api/client'
import type { Company, CurrencyReport, ReportCatalog } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ArrowDownIcon, ArrowUpIcon } from '../../components/icons'
import { saveFile } from '../../components/saveFile'
import { formatDateRange, formatInteger } from '../../format'
import { canExport, trialEnded } from '../../permissions'
import { useIsShared } from '../auth/session'
import { PlaceSummary } from '../geography/PlaceFilter'
import { usePlace } from '../geography/usePlace'
import { Change } from '../compare/Change'
import { ComparisonNote } from '../compare/CompareRows'
import { useComparison } from '../filters/useComparison'
import { FilterBar } from '../panel/FilterBar'
import { usePeriod } from '../panel/usePeriod'
import { SavedViews } from '../saved/SavedViews'
import { SCREENS } from '../saved/screens'
import { changeText, figureText, GOOD_WHEN_UP } from './cells'
import { ReportMail } from './ReportMail'
import { changeOf, toAddress, toQuery, type Definition } from './definition'
import '../../components/sortable.css'
import '../panel/Panel.css'
import { t, tn, tx } from '../../i18n'

const ReportChart = lazy(() => import('./ReportChart').then((m) => ({ default: m.ReportChart })))

const ROW_LIMITS = [10, 20, 50, 100, 1000]
const PRINT_ROWS = 1000

export function ReportView({ company, catalog, definition, first, last }: {
  company: Company, catalog: ReportCatalog, definition: Definition, first: string, last: string,
}) {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const periodState = usePeriod({ first, last })
  const { period } = periodState
  const [place, setPlace] = usePlace()
  const [offset, setOffset] = useState(0)
  const [printing, setPrinting] = useState(false)
  const scope = { ...period, ...place }
  // Un informe a medida lleva su propia comparación, y sin elegirla no compara (D120).
  const comparison = useComparison(periodState, 'none')
  const compare = comparison.query
  const asked = { ...toQuery(definition), ...compare }
  const key = JSON.stringify([company.id, scope, asked])
  // Con otro periodo, filtro o columnas se vuelve a la primera página.
  const [shownKey, setShownKey] = useState(key)
  if (shownKey !== key) {
    setShownKey(key)
    setOffset(0)
  }
  const report = useQuery({
    queryKey: ['report-run', key, offset, printing],
    queryFn: () => printing ? api.runReport(company.id, scope, asked, 0, PRINT_ROWS)
      : api.runReport(company.id, scope, asked, offset),
    placeholderData: keepPreviousData,
  })

  // Para imprimir se piden antes todas las filas (hasta 1000), no solo la página que se ve.
  useEffect(() => {
    if (printing && report.data && !report.isPlaceholderData) {
      window.print()
      const done = setTimeout(() => setPrinting(false))
      return () => clearTimeout(done)
    }
  }, [printing, report.data, report.isPlaceholderData])

  const template = catalog.templates.find((t) => t.id === params.get('informe'))
  const name = useSavedName(company, params.get('vista'))
  const title = name.view?.name ?? template?.name ?? t('Informe a medida')

  function change(next: Definition) {
    setParams((old) => toAddress(next, old))
  }

  function sortBy(column: string) {
    const current = definition.sort === column ? definition.direction ?? 'desc' : null
    const numeric = !definition.groups.includes(column)
    const direction = current === null ? (numeric && !column.startsWith('change_') ? 'desc' : 'asc') : current === 'asc' ? 'desc' : 'asc'
    change({ ...definition, sort: column, direction })
  }

  return (
    <div className="stack panel custom-report">
      <FilterBar company={company} state={periodState} comparison={comparison} place={[place, setPlace]}
                 saved={<SavedViews company={company} screen="report" period={periodState} />} />
      <div className="reports-head">
        <div>
          <Link className="touch-link no-print" to={`/empresas/${company.id}/informes`}>{t('← Todos los informes')}</Link>
          <h2 className="reports-title">{title}</h2>
        </div>
        <Actions company={company} scope={scope} query={asked} name={title}
                 printing={printing} onPrint={() => setPrinting(true)} />
      </div>
      <div className="no-print stack">
        <Columns catalog={catalog} definition={definition} onChange={change} />
        {name.view?.mine && <SaveChanges company={company} viewId={name.view.id} period={periodState.selection} />}
      </div>
      <ErrorMessage error={report.error} />
      {report.isPending && <Loading shape="page" text={t('Calculando…')} />}
      {report.data && !report.error && (
        <div className="stack" aria-busy={report.isFetching}>
          <p className="period-summary">
            <span className="print-only">{company.name} · </span>
            <strong>{formatDateRange(report.data.date_from, report.data.date_to)}</strong>
            <PlaceSummary company={company} period={period} place={place} />
          </p>
          <ComparisonNote comparison={report.data.comparison} />
          {report.data.by_currency.length === 0 && (
            <div className="notice">{t('No hay ventas confirmadas con estos filtros en el periodo.')}</div>
          )}
          {report.data.by_currency.length > 1 && (
            <div className="notice">
              {tn('Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  'Hay ventas en {n} monedas. Cada una se muestra aparte: los importes de monedas distintas no se convierten ni se suman.',
                  { n: report.data.by_currency.length })}
            </div>
          )}
          {report.data.by_currency.map((block) => (
            <Block key={block.currency} catalog={catalog} definition={definition} block={block}
                   offset={offset} pageSize={report.data.page_size} onOffset={setOffset} onSort={sortBy}
                   days={{ from: report.data.date_from, to: report.data.date_to < last ? report.data.date_to : last }} />
          ))}
          <div className="no-print">
            {name.view ? <ReportMail company={company} view={name.view} /> : (
              <p className="muted small">{t('Guarda el informe para poder recibirlo por correo cada semana o cada mes.')}</p>
            )}
          </div>
          <details className="card definitions">
            <summary>{t('¿Cómo se calcula?')}</summary>
            <ul>
              {definition.figures.map((id) => catalog.figures.find((f) => f.id === id)).map((figure) => figure && (
                <li key={figure.id}><strong>{figure.label}:</strong> {figure.definition}</li>
              ))}
              <li>{t('El total se calcula con todas las ventas, no sumando las filas: pedidos, clientes e importe medio no se pueden sumar.')}</li>
              <li>{t('Lo que no trae el dato va en su fila «Sin …». Los descuentos en su propia línea no son de ningún producto ni categoría.')}</li>
            </ul>
          </details>
        </div>
      )}
    </div>
  )
}

function useSavedName(company: Company, id: string | null) {
  const api = useApi()
  const views = useQuery({
    queryKey: ['saved-views', company.id], queryFn: () => api.listSavedViews(company.id),
    enabled: id !== null,
  })
  return { view: views.data?.find((view) => view.id === id) }
}

/** Guardar en el mismo informe lo que se ha cambiado. Solo quien lo guardó. */
function SaveChanges({ company, viewId, period }: {
  company: Company, viewId: string, period: { preset: string } | { custom: { from: string, to: string } },
}) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [address] = useSearchParams()
  const shared = useIsShared()
  const save = useMutation({
    mutationFn: () => {
      const values: Record<string, string> = {}
      for (const name of SCREENS.report.params) {
        const value = address.get(name)
        if (value) values[name] = value
      }
      if ('preset' in period) values.periodo = period.preset
      else Object.assign(values, { desde: period.custom.from, hasta: period.custom.to })
      return api.updateSavedView(company.id, viewId, { params: values })
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['saved-views', company.id] }),
  })
  if (shared || trialEnded(company)) return null
  return (
    <div className="reports-save">
      <button type="button" className="btn btn-secondary btn-sm" disabled={save.isPending} onClick={() => save.mutate()}>
        {t('Guardar cambios')}
      </button>
      {save.isSuccess && <p role="status" className="muted small">{t('Cambios guardados.')}</p>}
      <ErrorMessage error={save.error} />
    </div>
  )
}

/** Por qué se agrupa, qué columnas lleva y cuántas filas. Lo que no tiene sentido no se ofrece. */
function Columns({ catalog, definition, onChange }: {
  catalog: ReportCatalog, definition: Definition, onChange: (next: Definition) => void,
}) {
  const [main, second] = definition.groups
  const isTime = (id: string) => catalog.time_groups.includes(id)
  const fits = (without: string[], groups: string[]) => !groups.some((group) => without.includes(group))

  function regroup(groups: string[]) {
    let figures = definition.figures.filter((id) => {
      const figure = catalog.figures.find((f) => f.id === id)
      return figure && fits(figure.without, groups)
    })
    if (figures.length === 0) figures = ['net_sales']
    const sort = definition.sort && [...groups, ...figures, ...figures.map(changeOf)].includes(definition.sort) ? definition.sort : undefined
    onChange({ ...definition, groups, figures, sort, direction: sort ? definition.direction : undefined })
  }

  function toggle(id: string, on: boolean) {
    // En el orden de la lista, para que las columnas no salten.
    const figures = catalog.figures.map((f) => f.id)
      .filter((f) => f === id ? on : definition.figures.includes(f))
    const sort = (definition.sort === id || definition.sort === changeOf(id)) && !on ? undefined : definition.sort
    onChange({ ...definition, figures, sort, direction: sort ? definition.direction : undefined })
  }

  return (
    <details className="disclosure reports-columns">
      <summary>{t('Columnas y agrupación')}</summary>
      <div className="reports-columns-body">
        <div className="filter-row">
          <div className="field">
            <label htmlFor="report-group">{t('Agrupar por')}</label>
            <select id="report-group" className="select" value={main}
                    onChange={(e) => regroup([e.target.value, ...(second && second !== e.target.value
                      && !(isTime(second) && isTime(e.target.value)) ? [second] : [])])}>
              {catalog.groups.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="report-second">{t('Y después por')}</label>
            <select id="report-second" className="select" value={second ?? ''}
                    onChange={(e) => regroup(e.target.value ? [main, e.target.value] : [main])}>
              <option value="">{t('Nada más')}</option>
              {catalog.groups.filter((g) => g.id !== main && !(isTime(g.id) && isTime(main)))
                .map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="report-rows">{t('Cuántas filas')}</label>
            <select id="report-rows" className="select" value={definition.rows ?? ''}
                    onChange={(e) => onChange({ ...definition, rows: Number(e.target.value) || undefined })}>
              <option value="">{t('Todas')}</option>
              {ROW_LIMITS.map((n) => <option key={n} value={n}>{t('Las primeras {n}', { n: formatInteger(n) })}</option>)}
            </select>
          </div>
        </div>
        <fieldset className="reports-figures">
          <legend>{t('Columnas')}</legend>
          {catalog.figures.filter((f) => fits(f.without, definition.groups)).map((figure) => {
            const checked = definition.figures.includes(figure.id)
            return (
              <label key={figure.id}>
                <input type="checkbox" checked={checked}
                       disabled={(checked && definition.figures.length === 1)
                         || (!checked && definition.figures.length >= catalog.max_figures)}
                       onChange={(e) => toggle(figure.id, e.target.checked)} />
                {figure.label}
              </label>
            )
          })}
        </fieldset>
      </div>
    </details>
  )
}

function Actions({ company, scope, query, name, printing, onPrint }: {
  company: Company, scope: Parameters<ReturnType<typeof useApi>['runReport']>[1], query: ReportQuery,
  name: string, printing: boolean, onPrint: () => void,
}) {
  const api = useApi()
  const download = useMutation({
    mutationFn: (format: ExportFormat) => api.exportReport(company.id, scope, query, format, name),
    onSuccess: ({ blob, filename }) => saveFile(blob, filename),
  })
  return (
    <div className="export no-print">
      <div className="export-buttons" role="group" aria-label={t('Descargar o imprimir el informe')}>
        {canExport(company) && (['xlsx', 'csv'] as const).map((format) => (
          <button key={format} type="button" className="btn btn-secondary btn-sm" disabled={download.isPending}
                  onClick={() => download.mutate(format)}>
            {format === 'xlsx' ? 'Excel' : 'CSV'} {/* i18n: no */}
          </button>
        ))}
        <button type="button" className="btn btn-secondary btn-sm" disabled={printing} onClick={onPrint}>
          {t('Imprimir')}
        </button>
      </div>
      <ErrorMessage error={download.error} />
    </div>
  )
}

function Block({ catalog, definition, block, offset, pageSize, onOffset, onSort, days }: {
  catalog: ReportCatalog, definition: Definition, block: CurrencyReport, offset: number, pageSize: number,
  onOffset: (offset: number) => void, onSort: (column: string) => void,
  /** Los días del periodo de los que hay datos. */
  days: { from: string, to: string },
}) {
  const { groups, figures } = definition
  const groupLabel = (id: string) => catalog.groups.find((g) => g.id === id)?.label ?? id
  const figureOf = (id: string) => catalog.figures.find((f) => f.id === id)!
  const columns = [...groups.map((id) => ({ id, label: groupLabel(id), num: false })),
                   ...figures.map((id) => ({ id, label: figureOf(id).label, num: true }))]
  const money = figures.some((id) => figureOf(id).kind === 'amount')
  const caption = money ? t('Informe en {currency}', { currency: block.currency })
    : t('Informe de las ventas en {currency}', { currency: block.currency })
  const headingId = `report-${block.currency}`
  // Cada columna se puede ordenar también por su diferencia, si se compara (D120).
  const changes = block.total_change
    ? figures.filter((id) => figureOf(id).kind !== 'date')
      .map((id) => ({ id: changeOf(id), label: t('Diferencia: {figure}', { figure: figureOf(id).label }) })) : []
  const sorted = [...columns, ...changes].some((c) => c.id === definition.sort) ? definition.sort : undefined

  return (
    <section aria-labelledby={headingId} className="currency-block">
      <h3 id={headingId}>{caption}</h3>
      {block.chart && (
        <Suspense fallback={<Loading shape="chart" text={t('Cargando el gráfico…')} />}>
          <ReportChart chart={block.chart} group={groups[0]} label={figureOf(block.chart.figure).label}
                       kind={figureOf(block.chart.figure).kind} currency={block.currency} days={days} />
        </Suspense>
      )}
      <div className="sort-bar no-print">
        <label htmlFor={`${headingId}-sort`}>
          {tx('Ordenar por<hidden>: {what}</hidden>',
              { what: caption, hidden: (text) => <span className="visually-hidden">{text}</span> })}
        </label>
        <select id={`${headingId}-sort`} className="select" value={sorted ?? ''}
                onChange={(e) => e.target.value && onSort(e.target.value)}>
          {!sorted && <option value="">{t('El del informe')}</option>}
          {[...columns, ...changes].map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
        </select>
        {sorted && (
          <button type="button" className="btn btn-secondary" onClick={() => onSort(sorted)}>
            {definition.direction === 'asc' ? <ArrowUpIcon /> : <ArrowDownIcon />}
            {definition.direction === 'asc' ? t('De menor a mayor') : t('De mayor a menor')}
          </button>
        )}
      </div>
      <div className="table-wrap">
        <table className={`table table-records${columns.length >= (block.total_change ? 4 : 6) ? ' records-wide' : ''}`}>
          <caption className="visually-hidden">{caption}</caption>
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c.id} scope="col" className={c.num ? 'num' : undefined}
                    aria-sort={sorted === c.id ? (definition.direction === 'asc' ? 'ascending' : 'descending') : undefined}>
                  <button type="button" className="sort-button" onClick={() => onSort(c.id)}>
                    {c.label}
                    <span className="sort-arrow">
                      {sorted === c.id && (definition.direction === 'asc' ? <ArrowUpIcon /> : <ArrowDownIcon />)}
                    </span>
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {block.rows.map((row) => (
              <tr key={row.groups.map((c) => c.key).join('|')}>
                {row.groups.map((cell, i) => (
                  <td key={groups[i]} className={i === 0 ? 'cell-title' : undefined}
                      data-label={i === 0 ? undefined : groupLabel(groups[i])}>
                    {cell.label}
                    {cell.code && cell.code !== cell.label && <span className="muted small"> · {cell.code}</span>}
                    {cell.compared_with && (
                      <small className="report-compared-with">{t('comparado con {what}', { what: cell.compared_with })}</small>
                    )}
                  </td>
                ))}
                {figures.map((id, i) => (
                  <td key={id} className={i === 0 ? 'num cell-main' : 'num'}
                      data-label={i === 0 ? undefined : figureOf(id).label}>
                    {figureText(figureOf(id).kind, row.values[id])}
                    <CellChange figure={id} kind={figureOf(id).kind} previous={row.previous}
                                change={row.change} pct={row.change_pct} />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th scope="row" className="cell-title" colSpan={groups.length}>{t('Total')}</th>
              {figures.map((id, i) => (
                <td key={id} className={i === 0 ? 'num cell-main' : 'num'}
                    data-label={i === 0 ? undefined : figureOf(id).label}>
                  {figureText(figureOf(id).kind, block.total[id])}
                  <CellChange figure={id} kind={figureOf(id).kind} previous={block.total_previous}
                              change={block.total_change} pct={block.total_change_pct} />
                </td>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>
      {block.shown_rows < block.total_rows && (
        <p className="muted small">
          {t('El informe lleva {shown} de {total} filas. El total es de todas.',
             { shown: formatInteger(block.shown_rows), total: formatInteger(block.total_rows) })}
        </p>
      )}
      {block.shown_rows > pageSize && (
        <nav className="reports-pages no-print" aria-label={t('Páginas: {caption}', { caption })}>
          <button type="button" className="btn btn-secondary btn-sm" disabled={offset === 0}
                  onClick={() => onOffset(Math.max(0, offset - pageSize))}>
            {t('Anterior')}
          </button>
          <span className="muted small">
            {t('Filas {from} a {to} de {total}', {
              from: formatInteger(Math.min(offset + 1, block.shown_rows)),
              to: formatInteger(Math.min(offset + pageSize, block.shown_rows)), total: formatInteger(block.shown_rows),
            })}
          </span>
          <button type="button" className="btn btn-secondary btn-sm" disabled={offset + pageSize >= block.shown_rows}
                  onClick={() => onOffset(offset + pageSize)}>
            {t('Siguiente')}
          </button>
        </nav>
      )}
    </section>
  )
}

type Figures = { [figure: string]: string | null } | null | undefined

/** Debajo de una cifra, la del otro periodo y cuánto ha cambiado (D120). */
function CellChange({ figure, kind, previous, change, pct }: {
  figure: string, kind: string, previous: Figures, change: Figures, pct: Figures,
}) {
  const before = previous?.[figure]
  const difference = change?.[figure]
  if (before == null && difference == null) return null
  return (
    <span className="cell-compared">
      <small>{t('antes {value}', { value: figureText(kind, before) })}</small>
      {difference != null && (
        <Change change={difference} pct={pct?.[figure]} neutral={!GOOD_WHEN_UP.has(figure)}
                text={(value) => changeText(kind, value)} />
      )}
    </span>
  )
}
