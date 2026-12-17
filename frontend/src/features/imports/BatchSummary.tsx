/**
 * El resumen que calcula el importador para una carga (IMPORT_FORMAT.md §2.7).
 * Solo lo muestra: no recalcula nada.
 */

import type { ImportSummary } from '../../api/types'
import { formatAmount, formatDateTime, formatInteger } from '../../format'
import { lineTypeLabel } from '../../labels'

type Props = {
  summary: ImportSummary
  /** La zona horaria de la empresa: las fechas llegan en UTC. */
  timeZone: string
}

export function BatchSummary({ summary, timeZone }: Props) {
  // D24: nunca se muestran juntos importes de monedas distintas. El resumen suma
  // los importes por tipo sin separar monedas, así que con varias no se muestran.
  const currency = summary.currencies.length === 1 ? summary.currencies[0] : null
  const lineTypes = Object.entries(summary.line_type_counts)

  return (
    <section aria-labelledby="batch-summary" className="card stack">
      <h2 id="batch-summary">Resumen</h2>
      <p className="muted">
        Periodo:{' '}
        {summary.first_transaction && summary.last_transaction
          ? `${formatDateTime(summary.first_transaction, timeZone)} – ${formatDateTime(summary.last_transaction, timeZone)}`
          : 'sin líneas importadas'}
        {' '}({timeZone}).
        {' '}Monedas: {summary.currencies.join(', ') || '—'}.
      </p>

      <div className="table-wrap">
        <table className="table">
          <caption>Filas del archivo</caption>
          <thead>
            <tr>
              <th scope="col" className="num">Leídas</th>
              <th scope="col" className="num">Importadas</th>
              <th scope="col" className="num">Con advertencias</th>
              <th scope="col" className="num">Con errores (no importadas)</th>
              <th scope="col" className="num">Descartadas: vacías</th>
              <th scope="col" className="num">Descartadas: copias con el mismo identificador</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td className="num">{formatInteger(summary.rows_read)}</td>
              <td className="num">{formatInteger(summary.rows_imported)}</td>
              <td className="num">{formatInteger(summary.rows_with_warnings)}</td>
              <td className="num">{formatInteger(summary.rows_with_errors)}</td>
              <td className="num">{formatInteger(summary.rows_empty)}</td>
              <td className="num">{formatInteger(summary.rows_duplicate_line_id)}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="summary-columns">
        <div className="stack">
          <div className="table-wrap">
            <table className="table">
              <caption>Líneas por tipo</caption>
              <thead>
                <tr>
                  <th scope="col">Tipo</th>
                  <th scope="col" className="num">Líneas</th>
                  {currency && <th scope="col" className="num">Importe</th>}
                </tr>
              </thead>
              <tbody>
                {lineTypes.map(([lineType, count]) => (
                  <tr key={lineType}>
                    <td>{lineTypeLabel(lineType)}</td>
                    <td className="num">{formatInteger(count)}</td>
                    {currency && (
                      <td className="num">{formatAmount(summary.amount_by_line_type[lineType] ?? '0', currency)}</td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {summary.currencies.length > 1 && (
            <p className="notice">
              Los importes por tipo no se muestran: el archivo tiene varias monedas, y los importes de
              monedas distintas no se suman.
            </p>
          )}
        </div>

      <dl className="facts">
        <dt>Líneas sin cliente</dt>
        <dd>{formatInteger(summary.lines_without_customer)}</dd>
        <dt>Posibles duplicados</dt>
        <dd>{formatInteger(summary.possible_duplicates)}</dd>
        <dt>Anulaciones sin venta previa en el archivo</dt>
        <dd>{formatInteger(summary.cancellations_without_prior_sale)}</dd>
        <dt>Códigos de producto pasados a mayúsculas</dt>
        <dd>{formatInteger(summary.product_refs_uppercased)}</dd>
        <dt>Líneas con el signo corregido por el perfil</dt>
        <dd>{formatInteger(summary.lines_with_forced_sign)}</dd>
      </dl>
      </div>
    </section>
  )
}
