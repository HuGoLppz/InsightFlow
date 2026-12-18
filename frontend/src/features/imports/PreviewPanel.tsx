/**
 * Cómo quedarían las primeras filas del archivo con un perfil aún sin guardar
 * (POST …/imports/preview). Sin importes totales: se sumarían monedas (D24).
 */

import type { Preview } from '../../api/types'
import { asSentence, formatAmount, formatDateTime, formatInteger, formatQuantity } from '../../format'
import { lineTypeLabel } from '../../labels'
import { FIELD_GROUPS } from './fields'

// Los campos del perfil y el tipo de línea, que también tiene incidencias propias.
const FIELD_LABELS: Record<string, string> = {
  ...Object.fromEntries(FIELD_GROUPS.flatMap((group) => group.fields)),
  line_type: 'Tipo de línea',
}
const SHOWN_LINES = 10
const SHOWN_ISSUES = 10

export function PreviewPanel({ preview, timeZone }: { preview: Preview, timeZone: string }) {
  const { summary, lines, issues } = preview
  const counts = Object.entries(summary.line_type_counts)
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
          <table className="table">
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
              </tr>
            </thead>
            <tbody>
              {lines.slice(0, SHOWN_LINES).map((line) => (
                <tr key={line.source_row_number}>
                  <td className="num">{line.source_row_number}</td>
                  <td>{formatDateTime(line.transaction_date, timeZone)}</td>
                  <td>{lineTypeLabel(line.line_type)}</td>
                  <td>{line.document_id ?? '—'}</td>
                  <td>{line.product_name ?? line.product_ref ?? '—'}</td>
                  <td>{line.customer_ref ?? '—'}</td>
                  <td className="num">{line.quantity === null ? '—' : formatQuantity(line.quantity)}</td>
                  <td className="num">{formatAmount(line.amount, line.currency)}</td>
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
  if (issue.field) where.push(FIELD_LABELS[issue.field] ?? issue.field)
  const message = asSentence(issue.message)
  return `${where.join(' · ')}: ${/[.!?]$/.test(message) ? message : `${message}.`}`
}
