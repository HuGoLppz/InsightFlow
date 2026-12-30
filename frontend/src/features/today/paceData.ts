/** Los puntos del gráfico de «El mes, día a día». Solo para el dibujo. */

import type { CurrencyPace } from '../../api/types'

export type Point = CurrencyPace['points'][number]
export type Datum = {
  x: number, point: Point, now: number | null, before: number | null
  above: [number, number] | null, below: [number, number] | null
}

const drawn = (value: string | null) => (value === null ? null : Number(value))

/** Las marcas del eje, en cifras redondas: hasta el objetivo o lo más alto, y desde cero o lo más bajo. */
export function axisTicks(values: number[]): number[] {
  const high = Math.max(...values, 0), low = Math.min(...values, 0)
  const rough = (high - low) / 4 || 1
  const power = 10 ** Math.floor(Math.log10(rough))
  const step = [1, 2, 2.5, 5, 10].map((n) => n * power).find((n) => n >= rough)!
  const first = Math.floor(low / step)
  return Array.from({ length: Math.ceil(high / step) - first + 1 }, (_, i) => (first + i) * step)
}

/** Un punto por día y otro donde las líneas se cruzan, para que el color cambie justo ahí. */
export function toDraw(points: Point[]): Datum[] {
  const data: Datum[] = []
  points.forEach((point, x) => {
    const now = drawn(point.net_sales), before = drawn(point.previous)
    const last = data.at(-1)
    if (last && last.now !== null && last.before !== null && now !== null && before !== null) {
      const was = last.now - last.before, is = now - before
      if (was * is < 0) {
        const part = was / (was - is)
        const at = last.now + (now - last.now) * part
        data.push({ x: x - 1 + part, point: part < 0.5 ? last.point : point, now: at,
                    before: last.before + (before - last.before) * part, above: [at, at], below: [at, at] })
      }
    }
    const both = now !== null && before !== null
    data.push({ x, point, now, before,
                above: both ? [before, Math.max(now, before)] : null,
                below: both ? [Math.min(now, before), before] : null })
  })
  return data
}
