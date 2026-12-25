/**
 * En qué tipo de pantalla se está mostrando la aplicación (T51).
 *
 * Es la única definición de los tamaños: `CompanyLayout` la pone como clase en `.app` y las
 * hojas de estilo parten de ella. La navegación cambia de forma con la pantalla (barra
 * lateral, columna o barra inferior), y montar solo la que toca evita tener tres a la vez
 * en la página, dos de ellas ocultas.
 *
 * Un móvil tumbado es ancho pero muy bajo: por eso cuenta también la altura.
 */

import { useSyncExternalStore } from 'react'

export type Screen = 'phone' | 'tablet' | 'desktop'

const PHONE = '(max-width: 699px), (max-height: 500px) and (max-width: 1099px)'
const TABLET = '(max-width: 1099px)'

function currentScreen(): Screen {
  if (window.matchMedia(PHONE).matches) return 'phone'
  return window.matchMedia(TABLET).matches ? 'tablet' : 'desktop'
}

function subscribe(onChange: () => void): () => void {
  const queries = [PHONE, TABLET].map((query) => window.matchMedia(query))
  queries.forEach((query) => query.addEventListener('change', onChange))
  return () => queries.forEach((query) => query.removeEventListener('change', onChange))
}

export function useScreen(): Screen {
  return useSyncExternalStore(subscribe, currentScreen)
}
