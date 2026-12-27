/** Qué ve cada persona según la dirección: la presentación, la entrada o la aplicación (T53). */

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import './App'
import './landing/LandingPage'
import { Root } from './Root'
import { SELECTED_COMPANY_KEY } from './selectedCompany'
import { fakeFetch, json } from './test/fakeApi'
import { company } from './test/fixtures'
import { renderWithApi } from './test/render'

const ana = { id: 'u1', email: 'ana@tienda.example', display_name: 'Ana' }

function api({ loggedIn = false } = {}) {
  let open = loggedIn
  const closed = () => json(401, { detail: 'Inicia sesión para continuar.' })
  return fakeFetch({
    'GET /auth/me': () => (open ? json(200, ana) : closed()),
    'POST /auth/login': () => { open = true; return json(200, ana) },
    'POST /auth/logout': () => { open = false; return new Response(null, { status: 204 }) },
    'GET /companies': () => (open ? json(200, [company]) : closed()),
    'GET /company-deletions': () => json(200, []),
  })
}

const landing = () => screen.findByRole('heading', { level: 1, name: /Qué vendes/ })
const login = () => screen.findByRole('heading', { level: 1, name: 'Inicia sesión' })
const picker = () => screen.findByRole('heading', { name: 'Elige una empresa' })

describe('sin sesión', () => {
  it('la dirección principal enseña la presentación, y «Entrar» lleva al formulario', async () => {
    renderWithApi(<Root />, api())

    expect(await landing()).toBeInTheDocument()
    expect(screen.queryByLabelText('Contraseña')).not.toBeInTheDocument()
    await userEvent.click(screen.getAllByRole('link', { name: 'Entrar' })[0])
    expect(await login()).toBeInTheDocument()
  })

  it('la presentación no depende de la API: se ve aunque no responda', async () => {
    renderWithApi(<Root />, fakeFetch({ 'GET /auth/me': () => json(500, { detail: 'Error interno.' }) }))
    expect(await landing()).toBeInTheDocument()
  })

  it('la dirección de una empresa sigue pidiendo entrar', async () => {
    renderWithApi(<Root />, api(), { route: '/empresas/c1' })
    expect(await login()).toBeInTheDocument()
  })

  it('desde el formulario se vuelve a la presentación', async () => {
    renderWithApi(<Root />, api(), { route: '/entrar' })
    await login()
    await userEvent.click(screen.getByRole('link', { name: 'InsightFlow' }))
    expect(await landing()).toBeInTheDocument()
  })
})

describe('con sesión', () => {
  it('la dirección principal va a sus empresas, sin pasar por la presentación', async () => {
    renderWithApi(<Root />, api({ loggedIn: true }))
    expect(await picker()).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Qué vendes/ })).not.toBeInTheDocument()
  })

  it('al entrar desde «/entrar» va a sus empresas, y al salir vuelve al formulario', async () => {
    renderWithApi(<Root />, api(), { route: '/entrar' })
    await userEvent.type(await screen.findByLabelText('Email'), ana.email)
    await userEvent.type(screen.getByLabelText('Contraseña'), 'secreta')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))
    expect(await picker()).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    expect(await login()).toBeInTheDocument()
  })

  it('quien ya usa la aplicación no ve la presentación mientras se comprueba su sesión', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    renderWithApi(<Root />, fakeFetch({ 'GET /auth/me': () => new Promise<Response>(() => {}) }))
    expect(await screen.findByText('Cargando…')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Qué vendes/ })).not.toBeInTheDocument()
  })
})
