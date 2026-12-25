/**
 * Las medidas que comparten los gráficos de columnas y de líneas: así todos se ven iguales, y
 * en un móvil el dibujo no pierde ancho por unos números pensados para un ordenador (T51).
 */

import { useScreen } from '../../components/useScreen'

/** Columnas finas, con aire entre ellas y las esquinas redondeadas solo en el extremo. */
export const BAR = { maxBarSize: 24, radius: [4, 4, 0, 0] as [number, number, number, number] }

// En el propio eje y no en la hoja de estilos: Recharts escribe el color en línea, y mide los
// nombres con este tamaño para decidir cuáles caben.
const TICK = { fill: 'var(--ink-3)', fontSize: 13 }

export function useChartFrame() {
  const phone = useScreen() === 'phone'
  const height = phone ? 220 : 280
  return {
    container: { width: '100%', height, initialDimension: { width: 800, height } } as const,
    margin: { top: 8, right: phone ? 0 : 4, bottom: 0, left: 0 },
    // Marcas a intervalos iguales: sin esto se saltan unas sí y otras no según lo que mida cada una.
    x: { tick: TICK, tickLine: false, axisLine: false, interval: 'equidistantPreserveStart',
         minTickGap: phone ? 16 : 12 } as const,
    y: { tick: TICK, tickLine: false, axisLine: false, width: phone ? 54 : 64 } as const,
  }
}
