/**
 * Cómo quedarían las primeras filas del archivo con un perfil aún sin guardar
 * (POST …/imports/preview). Sin importes totales: se sumarían monedas (D24).
 */

import type { Preview } from '../../api/types'
import { asSentence, formatAmount, formatDateTime, formatInteger, formatQuantity } from '../../format'
import { lineTypeLabel } from '../../labels'
import { fieldLabel } from './fields'

const SHOWN_LINES = 10
const SHOWN_ISSUES = 10
// Solo salen si alguna de las líneas los trae (D80, D105 a D107).
const EXTRA_TEXTS = [
  ['store', 'Tienda'], ['channel', 'Canal'], ['seller', 'Vendedor'], ['supplier', 'Proveedor'], ['brand', 'Marca'],
  ['payment_method', 'Forma de pago'], ['customer_email', 'Correo'],
] as const

export function PreviewPanel({ preview, timeZone }: { preview: Preview, timeZone: string }) {
  const { summary, lines, issues } = preview
  const counts = Object.entries(summary.line_type_counts)
  const shown = lines.slice(0, SHOWN_LINES)
  const texts = EXTRA_TEXTS.filter(([field]) => shown.some((line) => line[field] !== null))
  const withTaxRate = shown.some((line) => line.tax_rate !== null)
  const withCost = shown.some((line) => line.cost_amount !== null)
  return (
    <section aria-labelledby="preview-title" className="stack preview">
      <h3 id="preview-title">Prueba con el archivo</h3>
      <p>
        {describeSummary(summary)}
        {!preview.complete && ' El archivo tiene más filas: la carga las revisará todas.'}
      </p>
      {counts.length > 0 && (
        <p className="muted">
          {counts.map(([type, count]) => `${lineTypeLabel(type)}: ${formatInteger(count)}`).join(' · ')}
        </p>
      )}
      {lines.length > 0 && (
        <div className="table-wrap">
          <table className="table table-records">
            <caption>Primeras líneas</caption>
            <thead>
              <tr>
                <th scope="col" className="num">Fila</th>
                <th scope="col">Fecha</th>
                <th scope="col">Tipo</th>
                <th scope="col">Pedido</th>
                <th scope="col">Producto</th>
                <th scope="col">Cliente</th>
                <th scope="col" className="num">Cantidad</th>
                <th scope="col" className="num">Importe</th>
                {withCost && <th scope="col" className="num">Coste</th>}
                {withTaxRate && <th scope="col" className="num">Tipo de impuesto</th>}
                {texts.map(([field, name]) => <th key={field} scope="col">{name}</th>)}
              </tr>
            </thead>
            <tbody>
              {shown.map((line, index) => (
                <tr key={`${line.source_row_number}-${index}`}>
                  <td className="num" data-label="Fila">{line.source_row_number}</td>
                  <td data-label="Fecha">{formatDateTime(line.transaction_date, timeZone)}</td>
                  <td data-label="Tipo">{lineTypeLabel(line.line_type)}</td>
                  <td data-label="Pedido">{line.document_id ?? '—'}</td>
                  <td className="cell-title">{line.product_name ?? line.product_ref ?? '—'}</td>
                  <td data-label="Cliente">{line.customer_ref ?? '—'}</td>
                  <td className="num" data-label="Cantidad">{line.quantity === null ? '—' : formatQuantity(line.quantity)}</td>
                  <td className="num cell-main">{formatAmount(line.amount, line.currency)}</td>
                  {withCost && (
                    <td className="num" data-label="Coste">
                      {line.cost_amount === null ? '—' : formatAmount(line.cost_amount, line.currency)}
                    </td>
                  )}
                  {withTaxRate && (
                    <td className="num" data-label="Tipo de impuesto">
                      {line.tax_rate === null ? '—' : `${formatQuantity(line.tax_rate)} %`}
                    </td>
                  )}
                  {texts.map(([field, name]) => (
                    <td key={field} data-label={name}>{line[field] ?? '—'}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {issues.length > 0 && (
        <div className="stack">
          <h4>Incidencias{issues.length > SHOWN_ISSUES && ` (las ${SHOWN_ISSUES} primeras de ${issues.length})`}</h4>
          <ul className="preview-issues">
            {issues.slice(0, SHOWN_ISSUES).map((issue, index) => (
              <li key={index}>{issueText(issue)}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

function describeSummary(summary: Preview['summary']): string {
  const rows = summary.rows_read === 1 ? 'De la primera fila' : `De las primeras ${formatInteger(summary.rows_read)} filas`
  const imported = `${formatInteger(summary.rows_imported)} ${summary.rows_imported === 1 ? 'importada' : 'importadas'}`
  const parts = [imported, `${formatInteger(summary.rows_with_errors)} con errores`,
                 `${formatInteger(summary.rows_with_warnings)} con advertencias`]
  if (summary.rows_discarded > 0) parts.push(`${formatInteger(summary.rows_discarded)} descartadas`)
  return `${rows}: ${parts.join(', ')}.`
}

function issueText(issue: Preview['issues'][number]): string {
  const where = [issue.row === null ? 'Toda la prueba' : `Fila ${issue.row}`]
  if (issue.field) where.push(fieldLabel(issue.field))
  const message = asSentence(issue.message)
  return `${where.join(' · ')}: ${/[.!?]$/.test(message) ? message : `${message}.`}`
}
