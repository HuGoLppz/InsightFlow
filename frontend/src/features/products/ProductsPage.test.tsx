/** Pantalla «Productos» (InsightFlow.md §7.2, D34 y D35), con el filtro por país (§7.3). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, later, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import '../../test/charts'
import { setScreen } from '../../test/screen'
import { renderWithApi } from '../../test/render'
import { chooseComparison, openFilters, openPeriod } from '../../test/filters'
import { ProductsPage } from './ProductsPage'
import { needWords, setLanguage } from '../../i18n'
import { leftovers, settled } from '../../test/spanish'

const plain = (text: string | null) => (text ?? '').replace(/\u00a0/g, ' ')

const coverage = { timezone: 'Europe/Madrid', first_day: '2010-12-01', last_day: '2011-12-09' }

const product = (ref: string, name: string | null, names: number, net: string, units: string | null) =>
  ({ product_ref: ref, product_name: name, names, net_sales: net, units })

const FIRST_PAGE = [
  product('22423', 'REGENCY CAKESTAND 3 TIER', 1, '164762.19', '13032'),
  product('85123A', 'WHITE HANGING HEART T-LIGHT HOLDER', 2, '99846.98', '35374'),
  product('M', 'Manual', 3, '50000.00', null),
]

function summaryFor(call: Call) {
  const p = call.url.searchParams
  return json(200, {
    timezone: 'Europe/Madrid', date_from: p.get('date_from'), date_to: p.get('date_to'),
    country: p.get('country'),
    by_currency: [{ currency: 'GBP', products: 3813, net_sales: '9792708.88', discounts: '-5696.22',
                    lines_without_product: 2, net_sales_without_product: '15.00' }],
    definitions: { net_sales: 'Ventas + anulaciones + devoluciones del producto.' },
  })
}

function listFor(call: Call) {
  const cursor = call.url.searchParams.get('cursor')
  return json(200, cursor
    ? { items: [product('47566', 'PARTY BUNTING', 1, '98302.98', '18022')], next_cursor: null }
    : { items: FIRST_PAGE, next_cursor: 'siguiente' })
}

function evolutionFor(call: Call) {
  const p = call.url.searchParams
  return json(200, {
    currency: p.get('currency'), product_ref: p.get('product_ref'), country: p.get('country'),
    granularity: p.get('granularity'), points: [{ period_start: '2011-11-01', net_sales: '1000.00' }],
  })
}

const countries = (call: Call) => json(200, {
  timezone: 'Europe/Madrid', date_from: call.url.searchParams.get('date_from'),
  date_to: call.url.searchParams.get('date_to'), definitions: {},
  by_currency: [{ currency: 'GBP', net_sales: '100.00', countries: [
    { key: 'GB', country_code: 'GB', country_label: null, net_sales: '90.00', share_pct: '90.0', orders: 9, customers: 9 },
    { key: 'FR', country_code: 'FR', country_label: null, net_sales: '10.00', share_pct: '10.0', orders: 1, customers: 1 },
  ] }],
})

/** Con dos meses, y los totales de cada producto de la primera página. */
function comparisonFor(call: Call) {
  const p = call.url.searchParams
  return json(200, {
    currency: p.get('currency'), country: p.get('country'), granularity: p.get('granularity'), definitions: {},
    products: p.getAll('product_ref').map((ref) => {
      const found = FIRST_PAGE.find((item) => item.product_ref === ref)!
      return { product_ref: ref, product_name: found.product_name, net_sales: found.net_sales, units: found.units,
               share_pct: '1.7', points: [{ period_start: '2011-10-01', net_sales: '10.00' },
                                          { period_start: '2011-11-01', net_sales: '1234.50' }] }
    }),
  })
}

const category = (key: string, name: string | null, net: string, share: string) =>
  ({ key, category: name, products: 2, net_sales: net, units: '7', share_pct: share })

const CATEGORIES = [category('label:hogar', 'Hogar', '80.00', '80.0'), category('none', null, '20.00', '20.0')]

const categoriesFor = (items: unknown[]) => (call: Call) => json(200, {
  timezone: 'Europe/Madrid', date_from: call.url.searchParams.get('date_from'),
  date_to: call.url.searchParams.get('date_to'), country: call.url.searchParams.get('country'),
  by_currency: [{ currency: 'GBP', net_sales: '100.00', discounts: '-5.00', categories: items }],
  definitions: { category: 'La categoría que trae cada línea del archivo.' },
})

const categoryComparisonFor = (call: Call) => json(200, {
  currency: 'GBP', country: null, granularity: call.url.searchParams.get('granularity'),
  categories: call.url.searchParams.getAll('category').map((key) => (
    { key, points: [{ period_start: '2011-11-01', net_sales: '55.00' }] })),
})

function routes(categories: unknown[] = CATEGORIES,
                extra: Record<string, (call: Call) => Response | Promise<Response>> = {}) {
  return fakeFetch({
    'GET /companies/c1/products/comparison': comparisonFor,
    'GET /companies/c1/categories': categoriesFor(categories),
    'GET /companies/c1/categories/comparison': categoryComparisonFor,
    'GET /companies/c1/indicators/coverage': () => json(200, coverage),
    'GET /companies/c1/countries': countries,
    'GET /companies/c1/products/summary': summaryFor,
    'GET /companies/c1/products': listFor,
    'GET /companies/c1/products/evolution': evolutionFor,
    ...extra,
  })
}

// La tabla aparece vacía mientras llegan los productos: se espera al primero.
async function table() {
  await screen.findByRole('link', { name: 'REGENCY CAKESTAND 3 TIER' })
  return screen.getByRole('table', { name: /Productos en GBP/ })
}
const lastCall = (fetch: ReturnType<typeof routes>, route: string) =>
  callsTo(fetch, `GET /companies/c1/products${route}`).at(-1)!.url.searchParams

describe('pantalla de productos', () => {
  it('compara cada producto con el año anterior, y se puede quitar (D120, D130)', async () => {
    const compared = { previous: '5000.00', change: '-5000.00', change_pct: '-100' }
    const comparison = { date_from: '2009-12-10', date_to: '2010-12-09', unavailable_reason: null, length_warning: null }
    const fetch = routes(CATEGORIES, {
      'GET /companies/c1/products/summary': async (call) => {
        const body = await summaryFor(call).json()
        if (!call.url.searchParams.get('compare')) return json(200, body)
        return json(200, { ...body, comparison, by_currency: [{ ...body.by_currency[0], compared }] })
      },
      'GET /companies/c1/products': (call) => json(200, { next_cursor: null, items: call.url.searchParams.get('compare')
        ? [{ ...FIRST_PAGE[0], net_sales: '0', compared }] : FIRST_PAGE }),
    })
    renderWithApi(<ProductsPage company={company} />, fetch)
    await screen.findByText(/Comparado con 10\/12\/2009 – 09\/12\/2010/)
    const after = await table()
    await waitFor(() => expect(plain(within(after).getByRole('row', { name: /REGENCY/ }).textContent)).toMatch(/0,005\.000,00Baja−5\.000,00/))
    await userEvent.click(within(after).getByRole('button', { name: /Diferencia/ }))
    await waitFor(() => expect([lastCall(fetch, '').get('order'), lastCall(fetch, '').get('direction'), lastCall(fetch, '').get('compare')])
      .toEqual(['change', 'asc', 'year']))

    await chooseComparison('Nada')
    await waitFor(() => expect(lastCall(fetch, '').get('compare')).toBeNull())
    expect(within(await table()).queryByRole('columnheader', { name: 'Antes' })).not.toBeInTheDocument()
  })

  it('si no se puede comparar, dice por qué y no pone columnas (D120)', async () => {
    renderWithApi(<ProductsPage company={company} />, routes(CATEGORIES, {
      'GET /companies/c1/products/summary': async (call) => json(200, { ...await summaryFor(call).json(), comparison: {
        date_from: null, date_to: null, unavailable_reason: 'los datos empiezan el 01/12/2010', length_warning: null } }),
    }), { route: '/?comparar=anterior' })
    expect(await screen.findByText('Sin comparación: los datos empiezan el 01/12/2010.')).toBeInTheDocument()
    expect(within(await table()).queryByRole('columnheader', { name: 'Antes' })).not.toBeInTheDocument()
  })

  it('abre con el mes de la última venta (D125), por ventas netas', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch)

    const rows = within(await table()).getAllByRole('row').slice(1)
    const asked = lastCall(fetch, '')
    expect([asked.get('date_from'), asked.get('date_to'), asked.get('order'), asked.get('currency')])
      .toEqual(['2011-12-01', '2011-12-09', 'net_sales', 'GBP'])
    expect(plain(rows[0].textContent)).toContain('REGENCY CAKESTAND 3 TIER')
    expect(plain(rows[0].textContent)).toContain('164.762,19')
    expect(plain(rows[0].textContent)).toContain('13.032')
    expect(plain(rows[1].textContent)).toContain('85123A · 2 descripciones')
    expect(within(rows[2]).getAllByRole('cell').at(-2)).toHaveTextContent('—')     // Sin unidades.
  })

  it('en el móvil, el elegido es su propia página, y se vuelve a la lista (D132)', async () => {
    setScreen('phone')
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?ver=productos&pais=FR' })
    await table()
    expect(screen.queryByRole('region', { name: 'REGENCY CAKESTAND 3 TIER' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('link', { name: 'WHITE HANGING HEART T-LIGHT HOLDER' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'WHITE HANGING HEART T-LIGHT HOLDER' })).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: /Productos en GBP/ })).not.toBeInTheDocument()
    await waitFor(() => expect(lastCall(fetch, '/evolution').get('product_ref')).toBe('85123A'))
    expect(lastCall(fetch, '/evolution').get('country')).toBe('FR')

    await userEvent.click(screen.getByRole('link', { name: '← Productos' }))
    expect(await table()).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1, name: 'Productos' })).toBeInTheDocument()
  })

  it('explica lo que la lista no incluye (D34)', async () => {
    renderWithApi(<ProductsPage company={company} />, routes())

    const block = await screen.findByRole('region', { name: 'Productos en GBP' })
    const text = plain(block.textContent)
    expect(text).toContain('3.813 productos')
    expect(text).toContain('9.792.709 GBP')   // Los totales, sin céntimos (D135).
    expect(text).toContain('−5.696,22 GBP')
    expect(text).toContain('15,00 GBP')
  })

  it('ordena por unidades', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch)
    await table()

    await userEvent.click(screen.getByRole('button', { name: 'Unidades' }))

    await waitFor(() => expect(lastCall(fetch, '').get('order')).toBe('units'))
    expect(screen.getByRole('columnheader', { name: 'Unidades' })).toHaveAttribute('aria-sort', 'descending')
  })

  it('filtra por el país de la dirección y deja quitar el filtro', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?pais=FR' })
    await table()

    await openFilters()
    expect(screen.getByLabelText('País')).toHaveDisplayValue('Francia')
    expect(lastCall(fetch, '').get('country')).toBe('FR')
    expect(lastCall(fetch, '/summary').get('country')).toBe('FR')

    await userEvent.selectOptions(screen.getByLabelText('País'), 'Todos los países')

    await screen.findByRole('option', { name: 'Todos los países', selected: true })
    await waitFor(() => expect(lastCall(fetch, '').get('country')).toBeNull())
  })

  it('enseña la evolución del primer producto y cambia al elegir otro', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?pais=FR' })

    expect(await screen.findByRole('region', { name: 'REGENCY CAKESTAND 3 TIER' }))
      .toBeInTheDocument()
    await userEvent.click(screen.getByRole('link', { name: 'WHITE HANGING HEART T-LIGHT HOLDER' }))

    expect(await screen.findByRole('region', { name: 'WHITE HANGING HEART T-LIGHT HOLDER' }))
      .toBeInTheDocument()
    const asked = lastCall(fetch, '/evolution')
    expect([asked.get('product_ref'), asked.get('country')]).toEqual(['85123A', 'FR'])
  })

  it('mientras llega el producto elegido no enseña las ventas del anterior', async () => {
    const answer = later()
    renderWithApi(<ProductsPage company={company} />, routes(undefined, {
      'GET /companies/c1/products/evolution': (call) => (
        call.url.searchParams.get('product_ref') === '85123A' ? answer.wait(() => evolutionFor(call)) : evolutionFor(call)),
    }))
    await screen.findByRole('cell', { name: /1\.000,00/ })

    await userEvent.click(screen.getByRole('link', { name: 'WHITE HANGING HEART T-LIGHT HOLDER' }))

    const chart = screen.getByRole('region', { name: /WHITE HANGING HEART/ })
    expect(within(chart).queryByText(/1\.000,00/)).not.toBeInTheDocument()
    answer.arrive()
    expect(await within(chart).findByRole('cell', { name: /1\.000,00/ })).toBeInTheDocument()
  })

  it('un enlace con el código de uno unido a otro enseña la evolución del principal (D118)', async () => {
    const fetch = routes(CATEGORIES, {
      'GET /companies/c1/products/evolution': async (call) =>
        json(200, { ...await evolutionFor(call).json() as object, product_ref: '22423' }),
      'GET /companies/c1/merges/group': () =>
        json(200, { main_code: '22423', codes: [{ code: 'VIEJO', name: 'CAKESTAND' }] }),
    })
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?producto=VIEJO&moneda=GBP&nombre=CAKESTAND' })

    expect(await screen.findByText('Reúne las ventas de varios códigos: 22423 (el principal), CAKESTAND (VIEJO).'))
      .toBeInTheDocument()
    expect(await screen.findByText(/1000|1\.000/)).toBeInTheDocument()
  })

  it('pide la página siguiente', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch)
    await table()

    await userEvent.click(screen.getByRole('button', { name: 'Ver más productos' }))

    expect(await screen.findByText('PARTY BUNTING')).toBeInTheDocument()
    expect(lastCall(fetch, '').get('cursor')).toBe('siguiente')
    expect(screen.queryByRole('button', { name: 'Ver más productos' })).not.toBeInTheDocument()
  })

  it('sin ventas confirmadas, invita a importar', async () => {
    renderWithApi(<ProductsPage company={company} />, fakeFetch({
      'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
    }))

    expect(await screen.findByRole('heading', { name: 'Aún no hay ventas confirmadas' })).toBeInTheDocument()
  })
})

describe('comparar productos (D54)', () => {
  const box = (name: string) => screen.getByRole('checkbox', { name: `Comparar ${name}` })

  it('con dos elegidos, los pone en un mismo gráfico y da sus totales', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?pais=FR&periodo=last12m' })
    await table()

    await userEvent.click(box('Manual'))
    expect(screen.getByText('Marca otro producto para comparar.')).toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/products/comparison')).toHaveLength(0)
    await userEvent.click(box('REGENCY CAKESTAND 3 TIER'))

    const compared = within(await screen.findByRole('table', { name: 'Productos comparados en GBP' }))
    const asked = lastCall(fetch, '/comparison')
    expect([asked.getAll('product_ref'), asked.get('country')]).toEqual([['M', '22423'], 'FR'])
    expect(plain(compared.getByRole('row', { name: /REGENCY/ }).textContent)).toContain('164.762,19')
    expect(plain(compared.getByRole('row', { name: /REGENCY/ }).textContent)).toContain('1,7 %')
    expect(within(await screen.findByRole('list', { name: 'Leyenda' })).getAllByRole('listitem').map((li) => li.textContent?.trim()))
      .toEqual(['Manual', 'REGENCY CAKESTAND 3 TIER'])
    expect(screen.queryByRole('heading', { name: /Evolución de las ventas netas/ })).not.toBeInTheDocument()

    await userEvent.click(screen.getByText('Ver los datos en una tabla'))
    const data = screen.getByRole('table', { name: /Comparación de las ventas netas por periodo/ })
    expect(plain(within(data).getByRole('row', { name: /noviembre de 2011/ }).textContent)).toContain('1.234,50')
  })

  it('al quitar uno, los demás conservan su color, y con uno solo vuelve su evolución', async () => {
    renderWithApi(<ProductsPage company={company} />, routes())
    await table()
    for (const name of ['Manual', 'REGENCY CAKESTAND 3 TIER', 'WHITE HANGING HEART T-LIGHT HOLDER']) {
      await userEvent.click(box(name))
    }
    const color = () => within(screen.getByRole('list', { name: 'Leyenda' }))
      .getByText('REGENCY CAKESTAND 3 TIER').querySelector('.swatch')!.className
    await screen.findByRole('button', { name: 'Quitar WHITE HANGING HEART T-LIGHT HOLDER de la comparación' })
    const before = color()

    await userEvent.click(screen.getByRole('button', { name: 'Quitar Manual de la comparación' }))
    expect(color()).toBe(before)

    await userEvent.click(box('REGENCY CAKESTAND 3 TIER'))
    expect(await screen.findByRole('heading', { name: /Evolución de las ventas netas/ })).toBeInTheDocument()
  })

  it('no deja elegir más de cinco', async () => {
    const many = Array.from({ length: 6 }, (_, i) => product(`P${i}`, `Producto ${i}`, 1, '1.00', '1'))
    renderWithApi(<ProductsPage company={company} />, fakeFetch({
      'GET /companies/c1/indicators/coverage': () => json(200, coverage),
      'GET /companies/c1/countries': countries,
      'GET /companies/c1/products/summary': summaryFor,
      'GET /companies/c1/products': () => json(200, { items: many, next_cursor: null }),
      'GET /companies/c1/products/evolution': evolutionFor,
      'GET /companies/c1/products/comparison': () => json(200, {
        currency: 'GBP', country: null, granularity: 'month', products: [], definitions: {} }),
    }))
    await screen.findByRole('checkbox', { name: 'Comparar Producto 0' })

    for (let i = 0; i < 5; i++) await userEvent.click(box(`Producto ${i}`))

    expect(box('Producto 5')).toBeDisabled()
    expect(box('Producto 4')).toBeEnabled()
    await userEvent.click(screen.getByRole('button', { name: 'Quitar la selección' }))
    expect(box('Producto 5')).toBeEnabled()
  })
})

describe('productos por categorías (D55)', () => {
  it('las lista con su peso y compara las elegidas', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch, { route: '/?pais=FR' })
    await table()

    await userEvent.click(screen.getByRole('button', { name: 'Categorías' }))

    const list = await screen.findByRole('table', { name: /Categorías en GBP/ })
    expect(within(list).getAllByRole('row').slice(1).map((r) => plain(r.textContent))).toEqual([
      expect.stringMatching(/Hogar.*80,00.*80,0 %/), expect.stringMatching(/Sin categoría.*20,00.*20,0 %/)])
    expect(callsTo(fetch, 'GET /companies/c1/categories')[0].url.searchParams.get('country')).toBe('FR')
    expect(await screen.findByRole('region', { name: 'Hogar' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('checkbox', { name: 'Comparar Sin categoría' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Comparar Hogar' }))

    expect(await screen.findByRole('heading', { name: 'Comparación de las ventas netas' })).toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/categories/comparison').at(-1)!.url.searchParams.getAll('category'))
      .toEqual(['none', 'label:hogar'])
  })

  it('si ninguna venta trae categoría, dice cómo tenerla', async () => {
    renderWithApi(<ProductsPage company={company} />, routes([category('none', null, '100.00', '100.0')]),
                  { route: '/?ver=categorias' })

    expect(await screen.findByText(/no traen categoría/)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('desde el buscador abre con ese producto elegido y toda la historia, aunque no esté en la primera página (D87)', async () => {
    const fetch = routes()
    renderWithApi(<ProductsPage company={company} />, fetch,
                  { route: '/?periodo=all&producto=99999&moneda=GBP&nombre=PARAGUAS' })

    expect(await screen.findByRole('region', { name: 'PARAGUAS' })).toBeInTheDocument()
    expect(lastCall(fetch, '/evolution').get('product_ref')).toBe('99999')
    expect(within(await openPeriod()).getByRole('button', { name: 'Todo', pressed: true })).toBeInTheDocument()
  })
})

describe('en otros idiomas', () => {
  it.each(['en', 'fr'] as const)('en %s no queda nada en español', async (language) => {
    await needWords('app')
    await setLanguage(language)
    try {
      const { container } = renderWithApi(<ProductsPage company={company} />, routes())
      await settled(container)
      expect(leftovers(container, [company.name, 'Ventas + anulaciones + devoluciones del producto.'])).toEqual([])
    } finally {
      await setLanguage('es')
    }
  })
})
