/**
 * Cómo quedarían las primeras filas del archivo con un perfil aún sin guardar
 * (POST …/imports/preview). Sin importes totales: se sumarían monedas (D24).
 */

import type { Preview } from '../../api/types'
import { asSentence, formatAmount, formatDateTime, formatInteger, formatQuantity } from '../../format'
import { lineTypeLabel } from '../../labels'
import { fieldLabel } from './fields'
import { labels, t, tn } from '../../i18n'

const SHOWN_LINES = 10
const SHOWN_ISSUES = 10
// Solo salen si alguna de las líneas los trae (D80, D105 a D107, D123 y D124).
const EXTRA_TEXTS = labels({
  store: 'Tienda', channel: 'Canal', seller: 'Vendedor', supplier: 'Proveedor', brand: 'Marca',
  payment_method: 'Forma de pago', discount_reason: 'Promoción', product_model: 'Modelo', product_size: 'Talla',
  product_color: 'Color', customer_email: 'Correo', customer_name: 'Nombre del cliente',
})

export function PreviewPanel({ preview, timeZone }: { preview: Preview, timeZone: string }) {
  const { summary, lines, issues } = preview
  const counts = Object.entries(summary.line_type_counts)
  const shown = lines.slice(0, SHOWN_LINES)
  const texts = (Object.keys(EXTRA_TEXTS) as (keyof typeof EXTRA_TEXTS)[]).filter((field) => shown.some((line) => line[field] !== null))
  const withTaxRate = shown.some((line) => line.tax_rate !== null)
  const withCost = shown.some((line) => line.cost_amount !== null)
  return (
    <section aria-labelledby="preview-title" className="stack preview">
      <h3 id="preview-title">{t('Prueba con el archivo')}</h3>
      <p>
        {describeSummary(summary)}
        {!preview.complete && ` ${t('El archivo tiene más filas: la carga las revisará todas.')}`}
      </p>
      {counts.length > 0 && (
        <p className="muted">
          {counts.map(([type, count]) => t('{label}: {value}', { label: lineTypeLabel(type), value: formatInteger(count) })).join(' · ')}
        </p>
      )}
      {lines.length > 0 && (
        <div className="table-wrap">
          <table className="table table-records">
            <caption>{t('Primeras líneas')}</caption>
            <thead>
              <tr>
                <th scope="col" className="num">{t('Fila')}</th>
                <th scope="col">{t('Fecha')}</th>
                <th scope="col">{t('Tipo')}</th>
                <th scope="col">{t('Pedido')}</th>
                <th scope="col">{t('Producto')}</th>
                <th scope="col">{t('Cliente')}</th>
                <th scope="col" className="num">{t('Cantidad')}</th>
                <th scope="col" className="num">{t('Importe')}</th>
                {withCost && <th scope="col" className="num">{t('Coste')}</th>}
                {withTaxRate && <th scope="col" className="num">{t('Tipo de impuesto')}</th>}
                {texts.map((field) => <th key={field} scope="col">{EXTRA_TEXTS[field]}</th>)}
              </tr>
            </thead>
            <tbody>
              {shown.map((line, index) => (
                <tr key={`${line.source_row_number}-${index}`}>
                  <td className="num" data-label={t('Fila')}>{line.source_row_number}</td>
                  <td data-label={t('Fecha')}>{formatDateTime(line.transaction_date, timeZone)}</td>
                  <td data-label={t('Tipo')}>{lineTypeLabel(line.line_type)}</td>
                  <td data-label={t('Pedido')}>{line.document_id ?? '—'}</td>
                  <td className="cell-title">{line.product_name ?? line.product_ref ?? '—'}</td>
                  <td data-label={t('Cliente')}>{line.customer_ref ?? '—'}</td>
                  <td className="num" data-label={t('Cantidad')}>{line.quantity === null ? '—' : formatQuantity(line.quantity)}</td>
                  <td className="num cell-main">{formatAmount(line.amount, line.currency)}</td>
                  {withCost && (
                    <td className="num" data-label={t('Coste')}>
                      {line.cost_amount === null ? '—' : formatAmount(line.cost_amount, line.currency)}
                    </td>
                  )}
                  {withTaxRate && (
                    <td className="num" data-label={t('Tipo de impuesto')}>
                      {line.tax_rate === null ? '—' : `${formatQuantity(line.tax_rate)} %`}
                    </td>
                  )}
                  {texts.map((field) => (
                    <td key={field} data-label={EXTRA_TEXTS[field]}>{line[field] ?? '—'}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {issues.length > 0 && (
        <div className="stack">
          <h4>{issues.length > SHOWN_ISSUES
            ? t('Incidencias (las {shown} primeras de {total})', { shown: SHOWN_ISSUES, total: issues.length })
            : t('Incidencias')}</h4>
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
  const rows = summary.rows_read === 1
    ? t('De la primera fila')
    : t('De las primeras {count} filas', { count: formatInteger(summary.rows_read) })
  const parts = [
    tn('{n} importada', '{n} importadas', { n: summary.rows_imported }),
    t('{count} con errores', { count: formatInteger(summary.rows_with_errors) }),
    t('{count} con advertencias', { count: formatInteger(summary.rows_with_warnings) }),
  ]
  if (summary.rows_discarded > 0) parts.push(tn('{n} descartadas', '{n} descartadas', { n: summary.rows_discarded }))
  return t('{label}: {value}.', { label: rows, value: parts.join(', ') })
}

function issueText(issue: Preview['issues'][number]): string {
  const where = [issue.row === null ? t('Toda la prueba') : t('Fila {row}', { row: issue.row })]
  if (issue.field) where.push(fieldLabel(issue.field))
  const message = asSentence(issue.message)
  return t('{label}: {value}', {
    label: where.join(' · '), value: /[.!?]$/.test(message) ? message : `${message}.`,
  })
}
