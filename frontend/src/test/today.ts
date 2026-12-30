/** Las respuestas de lo que solo pide «Hoy» (D131), para c1. */

import type { AttentionItem, CurrencyMovers, CurrencyPace, MoversCell } from '../api/types'
import { json, type Call } from './fakeApi'

const YEAR_BEFORE = { date_from: '2010-12-01', date_to: '2010-12-09', unavailable_reason: null, length_warning: null }

const other = (call: Call) => (call.url.searchParams.has('compare') ? YEAR_BEFORE : null)

export const cell = (net: string, previous: string | null, change: string | null, level: number | null): MoversCell =>
  ({ net_sales: net, previous, change: previous === null ? null : String(Number(net) - Number(previous)), change_pct: change, level })

export const MOVERS: CurrencyMovers = {
  currency: 'GBP', rows_are: 'category', more_rows: 0, more_stores: 0,
  stores: [{ key: 'label:centro', name: 'Centro' }, { key: 'label:web', name: 'Web' }],
  rows: [
    { key: 'label:tazas', name: 'Tazas',
      cells: [cell('900.40', '1000', '-9.96', -1), cell('300', '500', '-40', -3), cell('600.40', '500', '20.08', 2)] },
    { key: 'none', name: null, cells: [cell('50', '0', null, null), cell('50', '0', null, null), cell('0', '0', null, null)] },
  ],
}

export const PACE: CurrencyPace = {
  currency: 'GBP', difference: '-120.60', since: '2011-12-02', target: '1500.00',
  points: [
    { day: '2011-12-01', previous_day: '2010-12-01', net_sales: '100', previous: '80' },
    { day: '2011-12-02', previous_day: '2010-12-02', net_sales: '180', previous: '300.60' },
    { day: '2011-12-03', previous_day: '2010-12-03', net_sales: null, previous: '410' },
  ],
}

export const movers = (blocks: CurrencyMovers[] = [MOVERS]) => (call: Call) => json(200, {
  date_from: '2011-12-01', date_to: '2011-12-09', comparison: other(call), by_currency: blocks,
  definitions: { movers: 'Lo que más se vende.', level: 'Cálido es más; frío, menos.' },
})

export const pace = (blocks: CurrencyPace[] = [PACE], wholeMonth = true) => (call: Call) => json(200, {
  whole_month: wholeMonth, comparison: other(call), by_currency: blocks, definitions: { pace: 'Sumadas desde el primer día.' },
})

export const attention = (items: AttentionItem[] = []) => () => json(200, { currency: 'GBP', items })

/** Sin objetivo y sin nada que mirar. */
export const todayRoutes = {
  'GET /companies/c1/today/movers': movers(),
  'GET /companies/c1/today/pace': pace(),
  'GET /companies/c1/today/attention': attention(),
  'GET /companies/c1/targets/progress': () => json(200, { month: null, last_day: null, items: [], places: [] }),
}
