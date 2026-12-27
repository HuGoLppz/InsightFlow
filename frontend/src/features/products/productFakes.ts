/** Una API de mentira para los apartados de «Productos»: grupos, parados y compras juntas. */

import { fakeFetch, json, type Call } from '../../test/fakeApi'

export const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const product = (ref: string, name: string, group: string | null) =>
  ({ product_ref: ref, product_name: name, names: 1, net_sales: '100.00', units: '3', abc_group: group })

export function productRoutes(extra: Record<string, (call: Call) => Response | Promise<Response>> = {}) {
  return fakeFetch({
    'GET /companies/c1/indicators/coverage': () =>
      json(200, { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }),
    'GET /companies/c1/countries': () => json(200, {
      timezone: 'Europe/Madrid', date_from: '2010-12-10', date_to: '2011-12-09', definitions: {}, by_currency: [],
    }),
    'GET /companies/c1/products/summary': (call) => json(200, {
      timezone: 'Europe/Madrid', date_from: call.url.searchParams.get('date_from'),
      date_to: call.url.searchParams.get('date_to'), country: null, definitions: {},
      by_currency: [{ currency: 'GBP', products: 317, net_sales: '1000.00', discounts: '0',
                      lines_without_product: 0, net_sales_without_product: '0' }],
    }),
    'GET /companies/c1/products': () => json(200, {
      items: [product('22423', 'REGENCY CAKESTAND', 'a'), product('47566', 'PARTY BUNTING', 'b')], next_cursor: null,
    }),
    'GET /companies/c1/products/evolution': (call) => json(200, {
      currency: 'GBP', product_ref: call.url.searchParams.get('product_ref'), country: null,
      granularity: 'month', points: [],
    }),
    'GET /companies/c1/products/groups': () => json(200, {
      currency: 'GBP', products: 317, excluded_products: 2, excluded_net_sales: '-5.00', definitions: {},
      groups: [
        { group: 'a', products: 38, products_pct: '12.0', net_sales: '800.00', share_pct: '80.0' },
        { group: 'b', products: 60, products_pct: '18.9', net_sales: '150.00', share_pct: '15.0' },
        { group: 'c', products: 1, products_pct: '0.3', net_sales: '50.00', share_pct: '5.0' },
      ],
    }),
    'GET /companies/c1/products/stopping': () => json(200, {
      last_day: '2011-12-09', total: 1, next_cursor: null, definitions: {},
      items: [{ product_ref: 'T1', product_name: 'TAZA ROJA', sale_days: 4, usual_interval_days: '20',
                last_sale: '2011-11-20', days_without: 41, net_sales: '100.00' }],
    }),
    'GET /companies/c1/stock/product': () => json(200, { snapshot_date: null, item: null, days_used: null }),
    'GET /companies/c1/products/together': (call) => json(200, {
      currency: 'GBP', product_ref: call.url.searchParams.get('product'), orders: 100, product_orders: 80,
      lines_without_order: 0, min_orders: 20, definitions: {},
      items: [{ product_ref: 'R1', product_name: 'ROSES TEACUP', orders_together: 20, confidence_pct: '25.0',
                lift: '3.25' }],
    }),
    ...extra,
  })
}
