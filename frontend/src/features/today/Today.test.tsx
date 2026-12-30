/** Las partes de «Hoy»: el objetivo y su ritmo, qué sube y qué baja, qué mirar y el mes día a día. */

import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import '../../test/charts'
import type { AttentionItem, CompanyProgressItem, CurrencyPace, Movers, Pace } from '../../api/types'
import { useArrival } from '../../components/useArrival'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company, importingAnalyst } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { setScreen } from '../../test/screen'
import { attention, cell, MOVERS, PACE } from '../../test/today'
import { AttentionList } from './AttentionList'
import { Goal } from './Goal'
import { MoversMap } from './MoversMap'
import { PaceChart } from './PaceChart'
import { PlaceTargets } from './PlaceTargets'

const plain = (text: string | null) => (text ?? '').replace(/\s/g, ' ')
const coverage = { first: '2024-01-01', last: '2026-11-21' }
const PROGRESS = 'GET /companies/c1/targets/progress'

const item: CompanyProgressItem = {
  currency: 'EUR', target: '1000.00', net_sales: '450.0000', percent: '45.0', remaining: '550.0000', excess: '0',
  pace: { expected: '400.00', difference: '50.00', share_pct: '40.0', method: 'last_year' },
}
const progress = (items: unknown[], places: unknown[] = [], month = '2026-11-01') => fakeFetch({
  [PROGRESS]: () => json(200, { month, last_day: '2026-11-21', items, places }),
})

afterEach(() => setScreen('desktop'))

describe('el objetivo del mes en «Hoy» (D89 y D127)', () => {
  const goal = (items: unknown[], route = '/', who = company) => {
    const fetch = progress(items)
    return { fetch, ...renderWithApi(<Goal company={who} coverage={coverage} />, fetch, { route }) }
  }

  it('dice cuánto se lleva, qué parte es y si va por delante, hasta el último día con ventas', async () => {
    goal([item])
    const region = await screen.findByRole('region', { name: 'Objetivo de noviembre de 2026' })
    expect(plain(region.textContent)).toContain('50 € por delante del objetivo')
    expect(plain(region.textContent)).toContain('Llevas el 45,0 %1000 €'.replace('1000', '1.000'))
    expect(plain(region.textContent)).toContain('450,00 € de 1.000,00 €, con las ventas netas de noviembre de 2026 hasta el 21/11/2026.')
    expect(plain(region.textContent)).toContain('se había vendido el 40,0 % del mes: ya tocaría llevar 400 €')
    expect(screen.getByRole('progressbar', { name: 'Objetivo en EUR' })).toHaveAttribute('aria-valuenow', '45')
    expect(region).not.toHaveTextContent('de toda la empresa')
  })

  it('por detrás, dice cuánto; y si se reparte por días, también lo dice', async () => {
    goal([{ ...item, pace: { expected: '700.00', difference: '-250.00', share_pct: '70.0', method: 'days' } }])
    const region = await screen.findByRole('region')
    expect(plain(region.textContent)).toContain('250 € por detrás del objetivo')
    expect(region).toHaveTextContent('Repartido por días: cómo se calcula')
    expect(plain(region.textContent)).toContain('se reparte por igual entre los días: ya tocaría llevar el 70,0 %, 700 €')
  })

  it('al pasar el objetivo, dice por cuánto; al llegar justo, que está alcanzado', async () => {
    const { unmount } = goal([{ ...item, net_sales: '1100', percent: '110.0', remaining: '0', excess: '100', pace: null }])
    expect(plain((await screen.findByRole('region')).textContent)).toContain('Objetivo superado en 100 €')
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '100')
    unmount()
    goal([{ ...item, net_sales: '1000', percent: '100.0', remaining: '0', excess: '0', pace: null }])
    expect(await screen.findByText('Objetivo alcanzado')).toBeInTheDocument()
  })

  it('un mes acabado no va por delante ni por detrás: dice cuánto faltó', async () => {
    const fetch = fakeFetch({
      [PROGRESS]: () => json(200, { month: '2026-10-01', last_day: '2026-10-31', items: [item], places: [] }),
    })
    renderWithApi(<Goal company={company} coverage={coverage} />, fetch, { route: '/?desde=2026-10-01&hasta=2026-10-31' })
    const region = await screen.findByRole('region')
    expect(plain(region.textContent)).toContain('Faltan 550 € para el objetivo')
    expect(plain(region.textContent)).toContain('Llegó al 45,0 %')
    expect(callsTo(fetch, PROGRESS)[0].url.searchParams.get('month')).toBe('2026-10-01')
  })

  it('con otro periodo o con filtros, avisa de que es el del mes y el de toda la empresa', async () => {
    const { unmount, fetch } = goal([item], '/?periodo=last12m')
    expect(await screen.findByText('Es el objetivo de noviembre de 2026, de toda la empresa.')).toBeInTheDocument()
    expect(callsTo(fetch, PROGRESS)[0].url.searchParams.get('month')).toBeNull()
    unmount()
    goal([item], '/?pais=ES')
    expect(await screen.findByText('Es el objetivo de noviembre de 2026, de toda la empresa.')).toBeInTheDocument()
  })

  it('sin objetivo para el mes, lo dice y lleva a ponerlo (D135)', async () => {
    goal([])
    expect(await screen.findByText(/No hay objetivo para noviembre de 2026/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ponte uno' })).toHaveAttribute('href', '/empresas/c1/ajustes/objetivos')
  })

  it('en un mes ya pasado no propone ponerse uno', async () => {
    const fetch = progress([], [], '2026-08-01')
    renderWithApi(<Goal company={company} coverage={coverage} />, fetch, { route: '/' })
    await waitFor(() => expect(callsTo(fetch, PROGRESS)).toHaveLength(1))
    expect(screen.queryByText(/No hay objetivo/)).not.toBeInTheDocument()
  })

  it('sin objetivo para el mes no enseña nada a quien no puede ponerlo', async () => {
    const { fetch, container } = goal([], '/', importingAnalyst)
    await waitFor(() => expect(callsTo(fetch, PROGRESS)).toHaveLength(1))
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(container).toBeEmptyDOMElement()
  })
})

describe('los objetivos de cada tienda y vendedor (D122)', () => {
  it('se enseñan aunque la empresa no tenga', async () => {
    const place = (scope: string, name: string) => ({ ...item, scope, key: `label:${name}`, name })
    renderWithApi(<PlaceTargets company={company} coverage={coverage} />, progress([], [
      ...Array.from({ length: 7 }, (_, i) => place('store', `Tienda ${i}`)), place('seller', 'Ana')]))

    expect(await screen.findByRole('heading', { name: 'Objetivos de noviembre de 2026, por tienda y vendedor' })).toBeInTheDocument()
    expect(screen.getByText(/hasta el 21\/11\/2026\. No cambian con las fechas/)).toBeInTheDocument()
    const stores = screen.getByRole('region', { name: 'Por tienda' })
    expect(within(stores).getAllByRole('listitem')).toHaveLength(6)
    expect(plain(within(stores).getAllByRole('listitem')[0].textContent)).toBe('Tienda 045,0 %450 € de 1.000 €')
    await userEvent.click(within(stores).getByRole('button', { name: 'Ver los 7' }))
    expect(within(stores).getAllByRole('listitem')).toHaveLength(7)
    expect(screen.getByRole('region', { name: 'Por vendedor' })).toHaveTextContent('Ana')
    expect(screen.getByRole('progressbar', { name: 'Objetivo de Ana en EUR' })).toBeInTheDocument()
  })
})

describe('qué sube y qué baja en cada tienda (T58 y D131)', () => {
  const answer: Movers = {
    date_from: '2011-12-01', date_to: '2011-12-09', by_currency: [MOVERS],
    comparison: { date_from: '2010-12-01', date_to: '2010-12-09', unavailable_reason: null, length_warning: null },
    definitions: { movers: 'Lo que más se vende.', level: 'Cálido es más; frío, menos.' },
  }
  const show = (block = MOVERS, movers = answer, comparison: 'year' | 'none' = 'year') => renderWithApi(
    <MoversMap company={company} block={block} movers={movers} comparison={comparison} />, fakeFetch({}))
  const row = (name: RegExp) => screen.getByRole('row', { name })

  it('cada casilla dice su cambio con signo, y el color es el nivel de la API', () => {
    show()
    expect(screen.getByRole('table', { name: 'Qué sube y qué baja en cada tienda, en GBP' })).toBeInTheDocument()
    expect(screen.getAllByRole('columnheader').map((th) => th.textContent)).toEqual(['Categoría', 'Todas', 'Centro', 'Web'])
    const cells = within(row(/^Tazas/)).getAllByRole('cell')
    expect(cells.map((td) => plain(td.textContent))).toEqual(['−10,0 %', '−40,0 %', '+20,1 %'])
    expect(cells.map((td) => td.className)).toEqual(['level-cool-1', 'level-cool-3', 'level-warm-2'])
    expect(plain(cells[0].title)).toBe('900,40 GBP, frente a 1.000,00 GBP')
    expect(screen.getByText('Ventas de cada categoría, frente a los mismos días de un año antes.')).toBeInTheDocument()
  })

  it('el cambio también en dinero, y cada nombre lleva a sus productos (D135)', async () => {
    show()
    await userEvent.click(screen.getByRole('button', { name: 'En dinero' }))
    expect(within(row(/^Tazas/)).getAllByRole('cell').map((td) => plain(td.textContent))).toEqual(['−100 GBP', '−200 GBP', '+100 GBP'])
    expect(screen.getByRole('link', { name: 'Tazas' })).toHaveAttribute('href', expect.stringContaining('/empresas/c1/productos'))
    expect(screen.getByRole('link', { name: 'Centro' })).toHaveAttribute('href', expect.stringContaining('tienda='))
  })

  it('lo que antes no se vendía es «Nuevo», y sin ventas en ninguno, un guion', () => {
    show()
    const cells = within(row(/^Sin categoría/)).getAllByRole('cell')
    expect(cells.map((td) => td.textContent)).toEqual(['Nuevo', 'Nuevo', '—'])
    expect(cells.map((td) => td.className)).toEqual(['level-0', 'level-0', 'level-0'])
  })

  it('sin otro periodo, las ventas y sin escala de colores', () => {
    const bare = { ...MOVERS, rows: MOVERS.rows.map((r) => ({ ...r, cells: r.cells.map((c) => cell(c.net_sales, null, null, null)) })) }
    show(bare, { ...answer, comparison: null, by_currency: [bare] }, 'none')
    expect(screen.getByRole('table', { name: 'Qué se vende en cada tienda, en GBP' })).toBeInTheDocument()
    expect(plain(within(row(/^Tazas/)).getAllByRole('cell')[0].textContent)).toBe('900 GBP')
    expect(screen.queryByText(/Cálido es más/)).not.toBeInTheDocument()
    expect(screen.queryByText('Más')).not.toBeInTheDocument()
  })

  it('en un móvil, una tienda cada vez, con su importe', async () => {
    act(() => setScreen('phone'))
    show()
    expect(within(row(/^Tazas/)).getAllByRole('cell').map((td) => plain(td.textContent))).toEqual(['900 GBP', '−10,0 %'])
    await userEvent.selectOptions(screen.getByLabelText('Tienda'), 'Web')
    expect(within(row(/^Tazas/)).getAllByRole('cell').map((td) => plain(td.textContent))).toEqual(['600 GBP', '+20,1 %'])
  })

  it('sin tiendas ni categorías, los productos con su importe y su cambio', () => {
    show({ ...MOVERS, rows_are: 'product', stores: [], more_rows: 12,
           rows: [{ key: 'A', name: 'Taza azul', cells: [cell('30', '20', '50', 3)] }] })
    expect(screen.getAllByRole('columnheader').map((th) => th.textContent)).toEqual(['Producto', 'Ventas', 'Cambio'])
    expect(within(row(/^Taza azul/)).getAllByRole('cell').map((td) => plain(td.textContent))).toEqual(['30 GBP', '+50,0 %'])
    expect(screen.queryByLabelText('Tienda')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver todos los productos' })).toHaveAttribute('href', expect.stringMatching(/^\/empresas\/c1\/productos/))
  })

  it('lo que no cabe se dice, con su enlace', () => {
    show({ ...MOVERS, more_rows: 1, more_stores: 3 })
    expect(screen.getByRole('link', { name: 'Ver 1 categoría más' })).toHaveAttribute('href', expect.stringContaining('ver=categorias'))
    expect(screen.getByRole('link', { name: 'Ver 3 tiendas más' })).toHaveAttribute('href', expect.stringContaining('/ventas/tiendas'))
  })
})

describe('qué mirar esta semana (D126)', () => {
  const today = new Date().toISOString().slice(0, 10)
  const show = (items: AttentionItem[], { lastDay = today, batches = [] as unknown[] } = {}) => renderWithApi(
    <AttentionList company={company} place={{}} lastDay={lastDay} otherPeriod={false} />, fakeFetch({
      'GET /companies/c1/today/attention': attention(items),
      'GET /companies/c1/imports': () => json(200, { items: batches, next_cursor: null }),
    }))

  it('un asunto por tipo, en el orden de la API, y cada uno lleva a su lista', async () => {
    show([
      { kind: 'alert', count: 3, alert: { id: 'a1', kind: 'returns_spike', period: '2026-10-01', currency: 'GBP', value: '33448.49',
                                          reference: '10078.21', change_pct: null, months: 6, days: null } as unknown as NonNullable<AttentionItem['alert']> },
      { kind: 'stock', count: 7, coverage_days: 14 }, { kind: 'lapsing', count: 259 },
      { kind: 'declining', count: 1 }, { kind: 'stopping', count: 11 },
    ])
    const items = await screen.findAllByRole('listitem')
    expect(items.map((li) => li.querySelector('.attention-title')!.textContent)).toEqual([
      'Muchas devoluciones en octubre de 2026', '7 productos están agotados o se acaban en menos de 14 días', '259 clientes se están perdiendo',
      '1 cliente compra mucho menos que hace un año', '11 productos se están parando'])
    expect(within(items[0]).getByRole('link', { name: 'Ver los 3 avisos' })).toHaveAttribute('href', '/empresas/c1/avisos')
    const goes = (index: number) => within(items[index]).getByRole('link').getAttribute('href')
    expect([1, 2, 3, 4].map(goes)).toEqual([
      '/empresas/c1/productos/existencias', '/empresas/c1/clientes?ver=recuperar#lapsing-GBP', '/empresas/c1/clientes?ver=recuperar#declining-GBP',
      '/empresas/c1/productos?ver=parados#stopping-GBP'])
  })

  it('lo que falta para fiarse de las cifras va primero: cargas sin confirmar (D135)', async () => {
    show([{ kind: 'lapsing', count: 2 }], { batches: [{ id: 'b1', status: 'pending_review' }, { id: 'b2', status: 'confirmed' }] })
    const [first] = await screen.findAllByRole('listitem')
    expect(first).toHaveTextContent('Tienes 1 carga sin confirmar')
    expect(within(first).getByRole('link', { name: 'Revisarla' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b1')
  })

  it('y los días sin importar, desde una semana larga (D135)', async () => {
    const ago = (days: number) => new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10)
    const { unmount } = show([], { lastDay: ago(15) })
    expect(await screen.findByText(/Faltan las ventas de los últimos 1[34] días/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Importar un archivo' })).toHaveAttribute('href', '/empresas/c1/datos/importar')
    unmount()
    show([], { lastDay: ago(5) })
    expect(await screen.findByText(/^Nada urgente/)).toBeInTheDocument()
    expect(screen.queryByText(/Faltan las ventas/)).not.toBeInTheDocument()
  })

  it('sin nada que mirar, lo dice', async () => {
    show([])
    expect(await screen.findByText(/^Nada urgente/)).toBeInTheDocument()
  })
})

describe('el mes, día a día (D131)', () => {
  const answer: Pace = {
    whole_month: true, by_currency: [PACE], definitions: { pace: 'Sumadas desde el primer día.' },
    comparison: { date_from: '2010-12-01', date_to: '2010-12-09', unavailable_reason: null, length_warning: null },
  }
  const show = (block: CurrencyPace = PACE, pace: Pace = answer, than: string | null = 'que en 2010') => renderWithApi(
    <PaceChart block={block} pace={pace} comparison={than ? 'year' : 'none'} than={than} />, fakeFetch({}))

  it('dice desde cuándo va por debajo y por cuánto, y da los datos en una tabla', () => {
    show()
    expect(screen.getByRole('heading', { name: 'El mes, frente al año anterior y al objetivo' })).toBeInTheDocument()
    expect(plain(document.body.textContent)).toContain('Desde el 02/12, por debajo: 121 GBP menos que en 2010.')
    fireEvent.click(screen.getByText('Ver los datos en una tabla'))
    const table = screen.getByRole('table', { name: 'Ventas netas sumadas día a día, en GBP' })
    expect(within(table).getAllByRole('columnheader').map((th) => th.textContent)).toEqual(['Hasta el día', '2011', '2010'])
    // De los días que aún no han llegado no hay cifra, y no es un 0.
    expect(plain(within(table).getByRole('row', { name: /^03\/12\/2011/ }).textContent)).toBe('03/12/2011—410,00 GBP')
  })

  it('doce meses caen en dos años: no lleva el nombre de ninguno (D135)', () => {
    show({ ...PACE, points: [
      { day: '2011-01-15', previous_day: '2010-01-15', net_sales: '100', previous: '80' },
      { day: '2012-01-14', previous_day: '2011-01-14', net_sales: '180', previous: '300' }] },
         { ...answer, whole_month: false }, 'que un año antes')
    expect(screen.getAllByRole('columnheader', { hidden: true }).map((th) => th.textContent)).toEqual(['Hasta el día', 'Ahora', 'Un año antes'])
  })

  it('por encima todo el periodo, no nombra ningún día', () => {
    show({ ...PACE, difference: '40', since: '2011-12-01' })
    expect(screen.getByText(/40.GBP más que en 2010\.$/)).toBeInTheDocument()
    expect(screen.queryByText(/^Desde el/)).not.toBeInTheDocument()
  })

  it('sin comparar ni objetivo, solo el mes', () => {
    show({ ...PACE, difference: null, since: null, target: null,
           points: PACE.points.map((point) => ({ ...point, previous: null, previous_day: null })) },
         { ...answer, comparison: null }, null)
    expect(screen.getByRole('heading', { name: 'El mes, día a día' })).toBeInTheDocument()
    expect(screen.queryByRole('columnheader', { name: '2010' })).not.toBeInTheDocument()
  })
})

describe('llegar con un enlace a una parte de otra pantalla', () => {
  function Part({ ready }: { ready: boolean }) {
    return <section ref={useArrival<HTMLElement>('lapsing-EUR', ready)} />
  }

  it('baja hasta ella cuando ya tiene lo suyo, y solo si el enlace la nombra', () => {
    const scroll = vi.fn()
    Element.prototype.scrollIntoView = scroll
    try {
      const { unmount } = renderWithApi(<Part ready={false} />, fakeFetch({}), { route: '/#lapsing-EUR' })
      expect(scroll).not.toHaveBeenCalled()
      unmount()
      renderWithApi(<Part ready />, fakeFetch({}), { route: '/#lapsing-EUR' })
      expect(scroll).toHaveBeenCalledTimes(1)
      renderWithApi(<Part ready />, fakeFetch({}), { route: '/#declining-EUR' })
      expect(scroll).toHaveBeenCalledTimes(1)
    } finally {
      delete (Element.prototype as Partial<Element>).scrollIntoView
    }
  })

  it('si lo de encima carga después, vuelve a ella; en cuanto se toca algo, ya no', () => {
    const scroll = vi.fn()
    let grow = () => {}
    const before = globalThis.ResizeObserver
    Element.prototype.scrollIntoView = scroll
    globalThis.ResizeObserver = class {
      private watching = false
      constructor(changed: () => void) { grow = () => { if (this.watching) changed() } }
      observe() { this.watching = true }
      unobserve() { this.watching = false }
      disconnect() { this.watching = false }
    } as unknown as typeof ResizeObserver
    try {
      renderWithApi(<Part ready />, fakeFetch({}), { route: '/#lapsing-EUR' })
      grow()
      expect(scroll).toHaveBeenCalledTimes(2)
      fireEvent.wheel(window)
      grow()
      expect(scroll).toHaveBeenCalledTimes(2)
    } finally {
      globalThis.ResizeObserver = before
      delete (Element.prototype as Partial<Element>).scrollIntoView
    }
  })
})
