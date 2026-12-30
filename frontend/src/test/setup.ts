import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach, beforeEach } from 'vitest'
import { setScreen } from './screen'

// Los gráficos se cargan aparte (lazy) y la primera carga de Recharts, con la
// máquina ocupada, puede pasar del segundo que `findBy…` espera por defecto: un
// test del panel falló así una vez (entrada 47). Esperar más no frena los tests
// que pasan; solo tarda más en rendirse uno que falla.
configure({ asyncUtilTimeout: 3000 })

beforeEach(() => setScreen('desktop'))

afterEach(() => {
  cleanup()
  localStorage.clear()
  sessionStorage.clear()
})

// jsdom no tiene ResizeObserver, y los gráficos (Recharts) lo usan para medirse.
// En los tests basta con que exista: el tamaño lo da `initialDimension`.
class NoResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= NoResizeObserver as unknown as typeof ResizeObserver
