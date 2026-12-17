/** Tarea 4.1: conexión con la API y selección de empresa. */

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App, { SELECTED_COMPANY_KEY } from './App'
import { callsTo, fakeFetch, json } from './test/fakeApi'
import { company, otherCompany } from './test/fixtures'
import { renderWithApi } from './test/render'

// La empresa elegida abre el asistente de importación, que pide sus perfiles.
const workspaceRoutes = {
  'GET /companies/c1/profiles': () => json(200, []),
  'GET /companies/c3/profiles': () => json(200, []),
  'GET /profile-templates': () => json(200, []),
}

describe('selección de empresa', () => {
  it('lista las empresas del usuario con su rol', async () => {
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company, otherCompany]) })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('button', { name: /Empresa de demostración/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Tienda del barrio/ })).toBeInTheDocument()
    expect(screen.getByText(/Propietario/)).toBeInTheDocument()
    expect(screen.getByText(/Lector/)).toBeInTheDocument()
  })

  it('entra en la empresa elegida y la recuerda', async () => {
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company, otherCompany]), ...workspaceRoutes })
    renderWithApi(<App />, fetch)

    await userEvent.click(await screen.findByRole('button', { name: /Empresa de demostración/ }))

    expect(await screen.findByRole('heading', { level: 1, name: /Empresa de demostración/ })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBe('c1')
  })

  it('al volver, entra directamente en la empresa recordada', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company]), ...workspaceRoutes })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('heading', { level: 1, name: /Empresa de demostración/ })).toBeInTheDocument()
  })

  it('si la empresa recordada ya no está entre las suyas, pide elegir otra', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'borrada')
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company]) })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('button', { name: /Empresa de demostración/ })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()
  })

  it('permite cambiar de empresa', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = fakeFetch({ 'GET /companies': () => json(200, [company, otherCompany]), ...workspaceRoutes })
    renderWithApi(<App />, fetch)

    await userEvent.click(await screen.findByRole('button', { name: 'Cambiar de empresa' }))

    expect(await screen.findByRole('button', { name: /Tienda del barrio/ })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()
  })

  it('crea una empresa con la zona horaria indicada y entra en ella', async () => {
    const created = { id: 'c3', name: 'Nueva', timezone: 'Europe/Madrid', role: 'owner' as const }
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

    expect(await screen.findByRole('heading', { level: 1, name: /Nueva/ })).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies')[0].json).toEqual({ name: 'Nueva', timezone: 'Europe/Madrid' })
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBe('c3')
  })

  it('muestra el error de la API al crear una empresa', async () => {
    const fetch = fakeFetch({
      'GET /companies': () => json(200, []),
      'POST /companies': () => json(422, { detail: [{ msg: 'Value error, zona horaria desconocida: Marte' }] }),
    })
    renderWithApi(<App />, fetch)

    await userEvent.type(await screen.findByLabelText('Nombre'), 'Nueva')
    await userEvent.clear(screen.getByLabelText(/Zona horaria/))
    await userEvent.type(screen.getByLabelText(/Zona horaria/), 'Marte')
    await userEvent.click(screen.getByRole('button', { name: 'Crear empresa' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('zona horaria desconocida: Marte')
  })

  it('explica por qué no puede cargar las empresas', async () => {
    const fetch = fakeFetch({
      'GET /companies': () => json(503, { detail: 'No existe el usuario de desarrollo «dev@x». Créalo…' }),
    })
    renderWithApi(<App />, fetch)

    expect(await screen.findByRole('alert')).toHaveTextContent('No existe el usuario de desarrollo')
  })
})
