/** La frase que abre «Hoy»: «248.962 € en diciembre, un 8,8 % más que en 2025». */

import type { IndicatorSummary, WhyChanged } from '../../api/types'
import { formatDate, formatMoney, formatPercent } from '../../format'
import { perLanguage, t } from '../../i18n'
import type { Compared } from '../filters/useComparison'
import type { Period, Preset } from '../panel/period'
import { isMonth } from './useToday'

const conjunction = perLanguage((which) => new Intl.ListFormat(which, { type: 'conjunction' }))
const month = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'long', timeZone: 'UTC' }))
const monthOfYear = perLanguage((which) => new Intl.DateTimeFormat(which, { month: 'long', year: 'numeric', timeZone: 'UTC' }))

const wholeDay = perLanguage((which) => new Intl.DateTimeFormat(which, { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' }))

const utc = (day: string) => new Date(`${day}T00:00:00Z`)
const yearOf = (day: string) => day.slice(0, 4)

export type Asked = { period: Period, preset: Preset | null, lastDay: string }

function when({ period, preset, lastDay }: Asked): string {
  if (period.from === period.to) {
    const own = yearOf(period.from) === String(new Date().getFullYear())
    return t('el {date}', { date: own ? wholeDay().format(utc(period.from)) : formatDate(period.from) })
  }
  if (isMonth(period, lastDay)) {
    const own = yearOf(period.from) === String(new Date().getFullYear())
    return t('en {month}', { month: (own ? month() : monthOfYear()).format(utc(period.from)) })
  }
  switch (preset) {
    case 'last30': return t('en los últimos 30 días')
    case 'last3m': return t('en los últimos 3 meses')
    case 'last12m': return t('en los últimos 12 meses')
    case 'thisYear': return t('en lo que va de año')
    case 'all': return t('en total')
    default: return t('del {from} al {to}', { from: formatDate(period.from), to: formatDate(period.to) })
  }
}

/** «que en 2025»: lo que va detrás de «un 8,8 % más». */
export function than(comparison: Compared, asked: Asked, previous: Period): string {
  if (comparison === 'year') {
    return isMonth(asked.period, asked.lastDay)
      ? t('que en {year}', { year: yearOf(previous.from) }) : t('que un año antes')
  }
  if (comparison === 'previous') return t('que en el periodo anterior')
  return t('que del {from} al {to}', { from: formatDate(previous.from), to: formatDate(previous.to) })
}

/** Una cifra no se queda sola al empezar una línea: «un 8,8 %», «en 2025». */
export const headline = (...given: Parameters<typeof conclusion>) => conclusion(...given).replace(/ (?=\d)/g, '\u00a0')

/** Con varias monedas, sus importes y nada más: no se suman ni se comparan juntas (D24). */
function conclusion(data: IndicatorSummary, comparison: Compared, asked: Asked): string {
  const blocks = data.current.by_currency
  if (blocks.length === 0) return t('Sin ventas {when}', { when: when(asked) })
  const amount = conjunction().format(blocks.map((block) => formatMoney(String(block.net_sales.value ?? 0), block.currency)))
  const change = blocks.length === 1 && data.previous
    ? data.changes?.find((c) => c.currency === blocks[0].currency)?.net_sales : undefined
  if (!data.previous || !change?.available || change.value === null) {
    return t('{amount} {when}', { amount, when: when(asked) })
  }
  const other = than(comparison, asked, { from: data.previous.date_from, to: data.previous.date_to })
  // La dirección es la de la cifra redondeada que se ve.
  const rounded = Math.round(Number(change.value) * 10)
  if (rounded === 0) return t('{amount} {when}, lo mismo {than}', { amount, when: when(asked), than: other })
  const percent = formatPercent(String(change.value).replace('-', ''))
  return rounded > 0
    ? t('{amount} {when}, un {percent} más {than}', { amount, when: when(asked), percent, than: other })
    : t('{amount} {when}, un {percent} menos {than}', { amount, when: when(asked), percent, than: other })
}

const NAMED = 2

/** Las categorías (o los productos, sin ellas) que más suman y más restan, en el orden de la API (D108). */
export function movement(why: WhyChanged): string[] {
  if (why.by_currency.length !== 1) return []
  const [{ categories, products }] = why.by_currency
  const { up, down } = categories ?? products
  const names = (items: typeof up) =>
    conjunction().format(items.slice(0, NAMED).map(({ name }) => name ?? t('Sin categoría')))
  return [
    ...(up.length > 0 ? [t('Suben más: {names}.', { names: names(up) })] : []),
    ...(down.length > 0 ? [t('Bajan más: {names}.', { names: names(down) })] : []),
  ]
}
