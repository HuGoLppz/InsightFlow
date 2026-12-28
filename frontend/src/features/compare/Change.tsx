import { ArrowDownIcon, ArrowUpIcon, FlatIcon } from '../../components/icons'
import { formatAmount, formatPercentChange } from '../../format'
import { t } from '../../i18n'
import './Compare.css'

/**
 * Cuánto ha cambiado una cifra (D120): la diferencia, con su signo, y su porcentaje si lo hay.
 * `neutral`, si subir no es ni bueno ni malo (devoluciones, coste…).
 */
export function Change({ change, pct, currency, text, neutral = false }: {
  change: string, pct: string | null | undefined, currency?: string,
  /** Cómo se escribe la diferencia, sin signo; si no se dice, como un importe. */
  text?: (value: string) => string,
  neutral?: boolean,
}) {
  const value = Number(change)
  const direction = value > 0 ? 'up' : value < 0 ? 'down' : 'flat'
  const size = change.replace(/^-/, '')
  return (
    <span className="change">
      <span className={`delta delta-${neutral ? 'flat' : direction}`}>
        {direction === 'up' ? <ArrowUpIcon /> : direction === 'down' ? <ArrowDownIcon /> : <FlatIcon />}
        <span className="visually-hidden">
          {direction === 'up' ? t('Sube') : direction === 'down' ? t('Baja') : t('Sin cambios')}
        </span>
        {value > 0 ? '+' : value < 0 ? '−' : ''}{text ? text(size) : formatAmount(size, currency)}
      </span>
      {pct != null && <small className="change-pct">{formatPercentChange(pct)}</small>}
    </span>
  )
}
