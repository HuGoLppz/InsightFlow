/** Qué parte de las ventas tiene cliente identificado, y qué queda fuera (D29, D43). */

import type { CurrencyRfm } from '../../api/types'
import { asSentence, formatAmount, formatInteger, formatPercent } from '../../format'
import { t, tx } from '../../i18n'

/** Lo que hay que saber antes de leer la lista. */
export function CoverageNotices({ block }: { block: CurrencyRfm }) {
  return (
    <>
      {block.coverage_warning && <div className="notice notice-warn">{t('Aviso: {warning}.', { warning: block.coverage_warning })}</div>}
      {!block.available && (
        <div className="notice notice-warn">
          {t('Los grupos y la lista no están disponibles: {reason}.', { reason: block.reason ?? '' })}
        </div>
      )}
    </>
  )
}

export function Coverage({ block }: { block: CurrencyRfm }) {
  return (
    <section aria-label={t('Ventas con cliente identificado')} className="coverage">
      {block.net_sales_with_customer_pct !== null && (
        <p>
          {tx('El <b>{percent}</b> de las ventas netas tiene cliente identificado.',
              { percent: formatPercent(block.net_sales_with_customer_pct), b: (text) => <strong>{text}</strong> })}
        </p>
      )}
      <details className="kpi-definition">
        <summary>{t('¿Qué queda fuera?')}</summary>
        <p>
          {t('Tiene cliente el {percent} de las líneas.', { percent: formatPercent(block.lines_with_customer_pct) })}{' '}
          {t('Sin cliente: {lines} líneas y {amount} de ventas netas.',
             { lines: formatInteger(block.lines_without_customer),
               amount: formatAmount(block.net_sales_without_customer, block.currency) })}
        </p>
        <p>
          {t('Quedan fuera {without} clientes sin ninguna venta y {negative} con ventas netas 0 o negativas.',
             { without: formatInteger(block.excluded_without_sale),
               negative: formatInteger(block.excluded_without_positive_value) })}
        </p>
      </details>
      {/* D43: una cobertura por encima del 100 % es correcta; la nota explica por qué. */}
      {block.coverage_note && <p className="notice">{asSentence(block.coverage_note)}.</p>}
    </section>
  )
}
