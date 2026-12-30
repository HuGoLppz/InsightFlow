import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { IndicatorSummary, WhyChanged } from '../../api/types'
import { headline, movement, type Asked } from './headline'
import { axisTicks, toDraw } from './paceData'

beforeEach(() => vi.useFakeTimers({ now: new Date('2026-12-29T12:00:00Z') }))
afterEach(() => vi.useRealTimers())

const figure = (value: string | null) => ({ available: value !== null, value, reason: null })
const summary = (net: [string, string][], change: string | null, previous = true) => ({
  current: { by_currency: net.map(([currency, value]) => ({ currency, net_sales: figure(value) })) },
  previous: previous ? { date_from: '2025-12-01', date_to: '2025-12-20' } : null,
  changes: previous ? [{ currency: 'EUR', net_sales: figure(change) }] : null,
}) as unknown as IndicatorSummary

const month: Asked = { period: { from: '2026-12-01', to: '2026-12-20' }, preset: 'thisMonth' as Asked['preset'], lastDay: '2026-12-20' }
const say = (...given: Parameters<typeof headline>) => headline(...given).replace(/\s/g, ' ')

describe('la frase que abre «Hoy»', () => {
  it('dice cuánto, cuándo y frente a qué', () => {
    expect(say(summary([['EUR', '248962.07']], '8.8'), 'year', month)).toBe('248.962 € en diciembre, un 8,8 % más que en 2025')
    expect(say(summary([['EUR', '100']], '-3.25'), 'previous', month)).toBe('100 € en diciembre, un 3,3 % menos que en el periodo anterior')
  })

  it('si la cifra que se ve es 0,0 %, no dice que suba ni que baje', () => {
    expect(say(summary([['EUR', '100']], '0.04'), 'year', month)).toBe('100 € en diciembre, lo mismo que en 2025')
  })

  it('un mes de otro año lleva su año, y otro periodo, sus fechas o su nombre', () => {
    const past = { ...month, period: { from: '2025-12-01', to: '2025-12-31' }, preset: null }
    expect(say(summary([['EUR', '1']], null, false), 'none', past)).toBe('1 € en diciembre de 2025')
    expect(say(summary([['EUR', '1']], '5'), 'year', { ...month, period: { from: '2026-01-01', to: '2026-12-20' }, preset: 'thisYear' }))
      .toBe('1 € en lo que va de año, un 5,0 % más que un año antes')
    expect(say(summary([['EUR', '1']], '5'), 'custom', { ...month, period: { from: '2026-12-03', to: '2026-12-09' }, preset: null }))
      .toBe('1 € del 03/12/2026 al 09/12/2026, un 5,0 % más que del 01/12/2025 al 20/12/2025')
  })

  it('un solo día se dice como un día, no como un periodo', () => {
    expect(say(summary([['EUR', '1']], null, false), 'none', { ...month, period: { from: '2026-12-06', to: '2026-12-06' }, preset: null }))
      .toBe('1 € el domingo, 6 de diciembre')
  })

  it('con varias monedas da sus importes, sin sumarlos ni compararlos (D24)', () => {
    expect(say(summary([['EUR', '10'], ['USD', '20']], '8.8'), 'year', month)).toBe('10 € y 20 US$ en diciembre')
  })

  it('sin ventas, lo dice; y si no se puede calcular el cambio, solo el importe', () => {
    expect(say(summary([], null), 'year', month)).toBe('Sin ventas en diciembre')
    expect(say(summary([['EUR', '10']], null), 'year', month)).toBe('10 € en diciembre')
  })

  it('una cifra no se queda sola al empezar una línea', () => {
    expect(headline(summary([['EUR', '100']], '8.8'), 'year', month)).toMatch(/un\u00a08,8.%.* en\u00a02025$/)
  })
})

describe('qué sube y qué baja más, en una línea', () => {
  const items = (...names: (string | null)[]) => names.map((name) => ({ key: name ?? 'none', name, country_code: null, change: '1' }))
  const why = (block: object) => ({ by_currency: [block] }) as unknown as WhyChanged

  it('las dos primeras de cada lista, en el orden de la API', () => {
    expect(movement(why({ categories: { up: items('Abrigos', 'Punto', 'Camisas'), down: items(null) }, products: null })))
      .toEqual(['Suben más: Abrigos y Punto.', 'Bajan más: Sin categoría.'])
  })

  it('sin categorías, los productos; y lo que no hay no se dice', () => {
    expect(movement(why({ categories: null, products: { up: [], down: items('Taza') } }))).toEqual(['Bajan más: Taza.'])
  })
})

describe('el dibujo del mes, día a día', () => {
  const point = (net_sales: string | null, previous: string | null) => ({ day: '2026-12-01', previous_day: null, net_sales, previous })

  it('añade un punto justo donde se cruzan las dos líneas', () => {
    const data = toDraw([point('10', '0'), point('20', '40')])
    expect(data.map(({ x, now }) => [Number(x.toFixed(3)), Number(now!.toFixed(3))])).toEqual([[0, 10], [0.333, 13.333], [1, 20]])
    expect(data[0]).toMatchObject({ above: [0, 10], below: [0, 0] })
    expect(data[2]).toMatchObject({ above: [40, 40], below: [20, 40] })
  })

  it('un día sin datos no se dibuja como un 0', () => {
    expect(toDraw([point(null, '5')])[0]).toMatchObject({ now: null, before: 5, above: null, below: null })
  })

  it('las marcas del eje son redondas y llegan a lo más alto y a lo más bajo', () => {
    expect(axisTicks([366200, 248962])).toEqual([0, 100000, 200000, 300000, 400000])
    expect(axisTicks([-30, 80])).toEqual([-50, 0, 50, 100])
    expect(axisTicks([0])).toEqual([0])
  })
})
