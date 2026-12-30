import type { ReactNode } from 'react'
import type { ComparedFigures } from '../../api/types'
import { formatAmount } from '../../format'
import { t } from '../../i18n'
import { Change } from '../compare/Change'

export type Figure = { label: string, value: ReactNode, note?: ReactNode }

/** Las ventas netas y cuánto han cambiado. */
export function salesFigure(net: string, currency: string, compared: ComparedFigures | null | undefined): Figure {
  return {
    label: t('Ventas netas'), value: formatAmount(net, currency),
    note: compared && (
      <>
        <Change change={compared.change} pct={compared.change_pct} text={(value) => formatAmount(value, currency)} />
        <span className="figure-before">{t('antes {value}', { value: formatAmount(compared.previous, currency) })}</span>
      </>
    ),
  }
}
