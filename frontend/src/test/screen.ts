/**
 * Un `matchMedia` de mentira para probar la aplicación en cada tamaño de pantalla.
 *
 * La ventana de jsdom mide 1024×768, que aquí es una tablet: `setup.ts` pone antes de cada
 * test la de un ordenador. Solo entiende lo que usa `useScreen`: medidas máximas y mínimas,
 * unidas con «and» o con una coma.
 */

import { act } from '@testing-library/react'

const SIZES = {
  phone: [390, 844], 'phone-landscape': [844, 390], tablet: [768, 1024], desktop: [1440, 900],
} as const

export type ScreenSize = keyof typeof SIZES

const listeners = new Set<() => void>()
let [width, height]: readonly number[] = SIZES.desktop

function matches(query: string): boolean {
  return query.split(',').some((option) => option.split(' and ').every((part) => {
    const [, limit, side, value] = /\((max|min)-(width|height): (\d+)px\)/.exec(part) ?? []
    if (!limit) return false
    const size = side === 'width' ? width : height
    return limit === 'max' ? size <= Number(value) : size >= Number(value)
  }))
}

/** Pone la pantalla de un tamaño; si ya se está mostrando algo, avisa del cambio. */
export function setScreen(size: ScreenSize) {
  [width, height] = SIZES[size]
  window.matchMedia = ((query: string) => ({
    media: query,
    get matches() { return matches(query) },
    addEventListener: (_: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_: string, listener: () => void) => listeners.delete(listener),
  })) as unknown as typeof window.matchMedia
  act(() => listeners.forEach((listener) => listener()))
}
