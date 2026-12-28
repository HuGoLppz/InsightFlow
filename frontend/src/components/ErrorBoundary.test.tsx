/** Un fallo al dibujar una pantalla se explica: sin esto, React deja la página en blanco. */

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { fakeFetch, json } from '../test/fakeApi'
import { company } from '../test/fixtures'
import { renderWithApi } from '../test/render'
import { ErrorBoundary } from './ErrorBoundary'

function Broken(): never {
  throw new RangeError('detalle interno')
}

beforeEach(() => { vi.spyOn(console, 'error').mockImplementation(() => {}) })   // React también lo registra.
afterEach(() => { vi.restoreAllMocks() })

describe('ErrorBoundary', () => {
  it('explica el fallo, sin detalles internos, y ofrece recargar o volver al inicio', () => {
    render(<ErrorBoundary><Broken /></ErrorBoundary>)

    expect(screen.getByRole('alert')).toHaveTextContent('Esta página no se puede mostrar')
    expect(screen.getByRole('alert')).not.toHaveTextContent('detalle interno')
    expect(screen.getByRole('button', { name: 'Recargar la página' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir al inicio' })).toHaveAttribute('href', '/')
  })

  it('en una empresa deja el menú, y al ir a otra sección se recupera', async () => {
    const fetch = fakeFetch({
      'GET /companies': () => json(200, [company]),
      // Un dato imposible: la pantalla «Devoluciones» falla al dibujarse.
      'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'x', first_day: 'ayer', last_day: 'hoy' }),
      'GET /companies/c1/imports': () => json(200, { items: [], next_cursor: null }),
    })
    renderWithApi(<App />, fetch, { route: '/empresas/c1/ventas/devoluciones' })

    expect(await screen.findByRole('alert')).toHaveTextContent('Esta página no se puede mostrar')
    await userEvent.click(screen.getByRole('link', { name: 'Datos' }))

    expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Importar un archivo de ventas')
    expect(screen.queryByText('Esta página no se puede mostrar')).not.toBeInTheDocument()
  })
})
