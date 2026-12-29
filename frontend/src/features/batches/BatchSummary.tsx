/**
 * El resumen que calcula el importador para una carga (IMPORT_FORMAT.md §2.7).
 * Solo lo muestra: no recalcula nada.
 */

import type { ImportSummary } from '../../api/types'
import { formatAmount, formatDateTime, formatInteger } from '../../format'
import { lineTypeLabel } from '../../labels'
import { labels, t } from '../../i18n'

const ROW_COUNTS = labels({
  rows_read: 'Leídas',
  rows_imported: 'Importadas',
  rows_with_warnings: 'Con advertencias (importadas)',
  rows_with_errors: 'Con errores (no importadas)',
  rows_empty: 'Descartadas: vacías',
  rows_duplicate_line_id: 'Descartadas: copias con el mismo identificador de línea',
})

type Props = {
  summary: ImportSummary
  /** La zona horaria de la empresa: las fechas llegan en UTC. */
  timeZone: string
}

export function BatchSummary({ summary, timeZone }: Props) {
  // D24: un importe por moneda, nunca sumados. Una carga antigua con varias monedas
  // no los tiene: su resumen los sumaba y la migración no los pudo separar (T37).
  const currencies = summary.currencies.filter((currency) => currency in summary.amount_by_currency)
  const amountHeader = (currency: string) => (currencies.length === 1 ? t('Importe') : t('Importe en {currency}', { currency }))
  const lineTypes = Object.entries(summary.line_type_counts)

  return (
    <details className="disclosure">
      <summary>{t('Cómo se ha leído el archivo')}</summary>
      <div className="stack batch-summary">
      <p className="muted">
        {t('Periodo: {period} ({timeZone}).', {
          period: summary.first_transaction && summary.last_transaction
            ? `${formatDateTime(summary.first_transaction, timeZone)} – ${formatDateTime(summary.last_transaction, timeZone)}`
            : t('sin líneas importadas'),
          timeZone,
        })}
        {' '}{t('Monedas: {currencies}.', { currencies: summary.currencies.join(', ') || '—' })}
      </p>

      <div className="summary-columns">
        <div className="stack">
          {/* Una fila por concepto: con seis columnas, la tabla no cabía (entrada 47). */}
          <div className="table-wrap">
            <table className="table">
              <caption>{t('Filas del archivo')}</caption>
              <tbody>
                {(Object.keys(ROW_COUNTS) as (keyof typeof ROW_COUNTS)[]).map((key) => (
                  <tr key={key}>
                    <th scope="row">{ROW_COUNTS[key]}</th>
                    <td className="num">{formatInteger(summary[key])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="table-wrap">
            <table className="table table-records records-narrow">
              <caption>{t('Líneas por tipo')}</caption>
              <thead>
                <tr>
                  <th scope="col">{t('Tipo')}</th>
                  <th scope="col" className="num">{t('Líneas')}</th>
                  {currencies.map((currency) => (
                    <th key={currency} scope="col" className="num">{amountHeader(currency)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {lineTypes.map(([lineType, count]) => (
                  <tr key={lineType}>
                    <td className="cell-title">{lineTypeLabel(lineType)}</td>
                    <td className="num" data-label={t('Líneas')}>{formatInteger(count)}</td>
                    {currencies.map((currency) => {
                      const amount = summary.amount_by_currency[currency][lineType]
                      return (
                        <td key={currency} className="num cell-main">
                          {amount === undefined ? '—' : formatAmount(amount, currency)}
                        </td>
                      )
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {currencies.length < summary.currencies.length && (
            <p className="notice">
              {t('Esta carga es anterior a separar los importes por moneda: como tiene varias monedas, sus importes por tipo no se pueden mostrar.')}
            </p>
          )}
        </div>

      <dl className="facts">
        <dt>{t('Líneas sin cliente')}</dt>
        <dd>{formatInteger(summary.lines_without_customer)}</dd>
        {summary.lines_without_cost !== null && (
          <>
            <dt>{t('Ventas, anulaciones y devoluciones sin coste')}</dt>
            <dd>{formatInteger(summary.lines_without_cost)}</dd>
          </>
        )}
        <dt>{t('Posibles duplicados')}</dt>
        <dd>{formatInteger(summary.possible_duplicates)}</dd>
        <dt>{t('Anulaciones sin venta previa en el archivo')}</dt>
        <dd>{formatInteger(summary.cancellations_without_prior_sale)}</dd>
        <dt>{t('Códigos de producto pasados a mayúsculas')}</dt>
        <dd>{formatInteger(summary.product_refs_uppercased)}</dd>
        <dt>{t('Líneas con el signo corregido por el perfil')}</dt>
        <dd>{formatInteger(summary.lines_with_forced_sign)}</dd>
      </dl>
      </div>
      </div>
    </details>
  )
}
