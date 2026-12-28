/** Tarea 4.1 y estructura de la aplicación: empresas, direcciones y menú. */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'
import App, { SELECTED_COMPANY_KEY } from './App'
import type { Company } from './api/types'
import { callsTo, fakeFetch, json } from './test/fakeApi'
import { company, otherCompany } from './test/fixtures'
import './test/charts'
import { refocusWindow, settled } from './test/focus'
import { renderWithApi } from './test/render'
import { openAccount, pagesOf, sections, support } from './test/navigation'

const noSales = { timezone: 'Europe/Madrid', first_day: null, last_day: null }

// Dentro de una empresa, el panel pide sus días con ventas y el asistente, sus perfiles.
const workspaceRoutes = {
  'GET /companies/c1/indicators/coverage': () => json(200, noSales),
  'GET /companies/c3/indicators/coverage': () => json(200, noSales),
  'GET /companies/c1/profiles': () => json(200, []),
  'GET /companies/c1/api-keys': () => json(200, []),
  'GET /companies/c1/assistant-keys': () => json(200, []),
  'GET /companies/c1/benchmark': () => json(200, { sector: null, sectors: [], month: null, by_currency: [] }),
  'GET /profile-templates': () => json(200, []),
}

describe('selección de empresa', () => {
  it('lista las empresas del usuario con su rol', async () => {
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company, otherCompany]) })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('link', { name: /Empresa de demostración/ })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Tienda del barrio/ })).toBeInTheDocument()
    expect(screen.getByText('Propietario')).toBeInTheDocument()
    expect(screen.getByText('Lector')).toBeInTheDocument()
  })

  it('entra en el panel de la empresa elegida y la recuerda', async () => {
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company, otherCompany]), ...workspaceRoutes })
    renderWithApi(<App />, fetch)

    await userEvent.click(await screen.findByRole('link', { name: /Empresa de demostración/ }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Hoy' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Empresa de demostración' })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBe('c1')
  })

  it('al volver, entra directamente en la empresa recordada', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company]), ...workspaceRoutes })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('heading', { level: 1, name: 'Hoy' })).toBeInTheDocument()
  })

  it('si la empresa recordada ya no está entre las suyas, pide elegir otra', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'borrada')
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company]) })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('link', { name: /Empresa de demostración/ })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()
  })

  it('la dirección de una empresa ajena o inexistente lo explica', async () => {
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company]) })
    renderWithApi(<App />, fetch, { route: '/empresas/ajena' })

    expect(await screen.findByText(/no existe o no tienes acceso/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Elegir otra empresa' })).toHaveAttribute('href', '/')
  })

  it('permite cambiar de empresa', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company, otherCompany]), ...workspaceRoutes })
    renderWithApi(<App />, fetch)

    await userEvent.click(within(await openAccount()).getByRole('button', { name: 'Cambiar de empresa' }))

    expect(await screen.findByRole('link', { name: /Tienda del barrio/ })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()
  })

  it('crea una empresa con la zona horaria indicada y entra en ella', async () => {
    const created: Company = { ...company, id: 'c3', name: 'Nueva' }
    let companies = [company]
    const fetch = fakeFetch({
      'GET /companies': () => json(200, companies),
      'POST /companies': () => { companies = [company, created]; return json(201, created) },
      ...workspaceRoutes,
    })
    renderWithApi(<App />, fetch)

    await userEvent.type(await screen.findByLabelText('Nombre'), 'Nueva')
    expect(screen.getByLabelText(/Zona horaria/)).toHaveValue('Europe/Madrid')
    await userEvent.click(screen.getByRole('button', { name: 'Crear empresa' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Hoy' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Nueva' })).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies')[0].json).toEqual({ name: 'Nueva', timezone: 'Europe/Madrid' })
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBe('c3')
  })

  it('muestra el error de la API al crear una empresa', async () => {
    const fetch = fakeFetch({
      'GET /companies': () => json(200, []),
      'GET /company-deletions': () => json(200, []),
      'POST /companies': () => json(422, { detail: [{ msg: 'Zona horaria desconocida: Marte.' }] }),
    })
    renderWithApi(<App />, fetch)

    await userEvent.type(await screen.findByLabelText('Nombre'), 'Nueva')
    await userEvent.clear(screen.getByLabelText(/Zona horaria/))
    await userEvent.type(screen.getByLabelText(/Zona horaria/), 'Marte')
    await userEvent.click(screen.getByRole('button', { name: 'Crear empresa' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Zona horaria desconocida: Marte.')
  })

  it('explica por qué no puede cargar las empresas', async () => {
    const fetch = fakeFetch({
      'GET /companies': () => json(503, { detail: 'No existe el usuario de desarrollo «dev@x». Créalo…' }),
    })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('alert')).toHaveTextContent('No existe el usuario de desarrollo')
  })
})

describe('un fallo al refrescar en segundo plano', () => {
  it('no quita lo que se está viendo', async () => {
    let down = false
    const fetch = fakeFetch({
      'GET /companies': () => (down ? json(503, { detail: 'La API se está reiniciando.' }) : json(200, [company])),
    })
    renderWithApi(<App />, fetch)
    await screen.findByRole('link', { name: /Empresa de demostración/ })

    down = true
    refocusWindow()
    await waitFor(() => expect(callsTo(fetch, 'GET /companies')).toHaveLength(5))      // Con sus tres reintentos.
    await settled()

    expect(screen.getByRole('link', { name: /Empresa de demostración/ })).toBeInTheDocument()
    expect(screen.queryByText('La API se está reiniciando.')).not.toBeInTheDocument()
  })
})

describe('menú', () => {
  it('lleva al asistente de importación y marca la sección activa', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company]), ...workspaceRoutes })
    renderWithApi(<App />, fetch)

    await screen.findByRole('heading', { level: 1, name: 'Hoy' })
    expect(within(await sections()).getByRole('link', { name: 'Hoy' })).toHaveAttribute('aria-current', 'page')
    await userEvent.click(within(await support()).getByRole('link', { name: 'Datos' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Importar un archivo de ventas' })).toBeInTheDocument()
    expect(within(await support()).getByRole('link', { name: 'Datos' })).toHaveAttribute('aria-current', 'page')
    expect(within(await pagesOf('Datos')).getByRole('link', { name: 'Importar' })).toHaveAttribute('aria-current', 'page')
    expect(within(await sections()).getByRole('link', { name: 'Hoy' })).not.toHaveAttribute('aria-current')
  })

  it('lleva a la pantalla de clientes, también a quien solo puede consultar', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = fakeFetch({
      'GET /companies': () => json(200, [{ ...company, role: 'reader', permissions: ['view'] }]),
      ...workspaceRoutes,
    })
    renderWithApi(<App />, fetch)

    await screen.findByRole('heading', { level: 1, name: 'Hoy' })
    await userEvent.click(within(await sections()).getByRole('link', { name: 'Clientes' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Clientes' })).toBeInTheDocument()
    expect(within(await sections()).getByRole('link', { name: 'Clientes' })).toHaveAttribute('aria-current', 'page')
  })
})

describe('direcciones de antes (T57)', () => {
  it.each([
    ['informe?mes=2026-11', '/informes/mes?mes=2026-11'],
    ['existencias', '/productos/existencias'],
    ['paises?desde=2026-01-01&hasta=2026-02-01', '/ventas/paises?desde=2026-01-01&hasta=2026-02-01'],
    ['pedido?numero=7', '/ventas/pedido?numero=7'],
    ['cargas/b1', '/datos/cargas/b1'],
    ['miembros#invitar', '/ajustes/miembros#invitar'],
    ['ventas', '/ventas/paises'],
    ['datos', '/datos/importar'],
  ])('«%s» lleva a «%s»', async (from, to) => {
    function Address() {
      const { pathname, search, hash } = useLocation()
      return <output aria-label="dirección">{pathname}{search}{hash}</output>
    }
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company]), ...workspaceRoutes })
    renderWithApi(<><App /><Address /></>, fetch, { route: `/empresas/c1/${from}` })
    await waitFor(() => expect(screen.getByRole('status', { name: 'dirección' })).toHaveTextContent(`/empresas/c1${to}`))
  })
})
