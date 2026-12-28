/** El título de cada pantalla: en la pestaña y con el foco al llegar. */

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useCallback, useRef } from 'react'
import { Link, MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { expect, it } from 'vitest'
import { Announce } from './announced'
import { PageHeader } from './PageHeader'

function Pages() {
  const shown = useRef(useLocation().pathname)
  const announce = useCallback((pathname: string) => {
    const other = shown.current !== pathname
    shown.current = pathname
    return other
  }, [])
  return (
    <Announce.Provider value={announce}>
      <Link to="/b">Ir a B</Link>
      <Link to="/b?pais=ES">Filtrar B</Link>
      <Routes>
        <Route path="/a" element={<PageHeader title="Pantalla A" />} />
        <Route path="/b" element={<PageHeader title="Pantalla B" />} />
      </Routes>
    </Announce.Provider>
  )
}

it('cada pantalla pone su título en la pestaña, y al llegar a otra recibe el foco', async () => {
  const { unmount } = render(<MemoryRouter initialEntries={['/a']}><Pages /></MemoryRouter>)
  expect(document.title).toBe('Pantalla A · InsightFlow')
  expect(document.body).toHaveFocus()                       // Al abrir no se mueve nada.

  await userEvent.click(screen.getByRole('link', { name: 'Ir a B' }))
  expect(document.title).toBe('Pantalla B · InsightFlow')
  expect(screen.getByRole('heading', { name: 'Pantalla B' })).toHaveFocus()

  // Un filtro también cambia la dirección, pero no es otra pantalla.
  await userEvent.click(screen.getByRole('link', { name: 'Filtrar B' }))
  expect(screen.getByRole('link', { name: 'Filtrar B' })).toHaveFocus()
  unmount()
  expect(document.title).toBe('InsightFlow: análisis de ventas y clientes')
})
