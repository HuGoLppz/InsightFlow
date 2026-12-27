/** Crear una cuenta desde la web (D94) y lo que se ve mientras dura la prueba y al acabar. */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import '../../App'
import '../../landing/LandingPage'
import type { Company } from '../../api/types'
import { Root } from '../../Root'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

const SIGNUP = 'POST /auth/signup'
const CONFIRM = 'POST /auth/signup/confirm'
const loggedOut = { 'GET /auth/me': () => json(401, { detail: 'Inicia sesión para continuar.' }) }
const open = { ...loggedOut, 'GET /auth/signup': () => json(200, { open: true }) }
const PASSWORD = 'una clave nueva y larga'
const active = { ends_at: '2027-01-26T09:00:00+00:00', days_left: 12 }
const over = { ends_at: '2026-12-01T09:00:00+00:00', days_left: 0 }
const ana = { id: 'u1', email: 'ana@tienda.example', display_name: 'Ana', shared: false, trial: active }

beforeEach(() => localStorage.clear())

describe('con el registro abierto', () => {
  it('la presentación ofrece probarlo y no habla de pedir una cuenta', async () => {
    renderWithApi(<Root />, fakeFetch(open))

    const links = await screen.findAllByRole('link', { name: 'Pruébalo 30 días' })
    expect(links).toHaveLength(3)       // cabecera, principio y final
    for (const link of links) expect(link).toHaveAttribute('href', '/crear-cuenta')
    expect(within(screen.getByRole('banner')).getByRole('link', { name: 'Entrar' })).toBeInTheDocument()
    expect(document.body).not.toHaveTextContent('No hay registro abierto')
  })

  it('el formulario de entrada lleva a crear la cuenta', async () => {
    renderWithApi(<Root />, fakeFetch(open), { route: '/entrar' })
    expect(await screen.findByRole('link', { name: 'Crea la tuya' })).toHaveAttribute('href', '/crear-cuenta')
  })
})

it.each([
  ['cerrado', () => json(200, { open: false })],
  ['sin saberse, porque la API falla', () => json(500, { detail: 'Error interno.' })],
])('con el registro %s, no se ofrece', async (_, answer) => {
  const fetch = fakeFetch({ ...loggedOut, 'GET /auth/signup': answer })
  renderWithApi(<Root />, fetch, { route: '/entrar' })

  expect(await screen.findByText(/Las crea el administrador/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link', { name: 'InsightFlow' }))
  expect(await screen.findByText(/No hay registro abierto/)).toBeInTheDocument()
  expect(callsTo(fetch, 'GET /auth/signup').length).toBeGreaterThan(0)
  expect(screen.queryByRole('link', { name: 'Pruébalo 30 días' })).not.toBeInTheDocument()
})

describe('crear la cuenta', () => {
  async function fill() {
    await userEvent.type(screen.getByLabelText('Tu nombre'), 'Ana')
    await userEvent.type(screen.getByLabelText('Email'), 'ana@tienda.example')
    await userEvent.type(screen.getByLabelText('Elige una contraseña'), PASSWORD)
    await userEvent.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))
  }

  it('manda al correo sin decir si ya había una cuenta', async () => {
    const fetch = fakeFetch({ ...open, [SIGNUP]: () => new Response(null, { status: 202 }) })
    renderWithApi(<Root />, fetch, { route: '/crear-cuenta' })
    expect(screen.getByLabelText('Elige una contraseña')).toHaveAccessibleDescription(/Al menos 12 caracteres/)
    await fill()

    expect(await screen.findByRole('status')).toHaveTextContent('enviado un mensaje a ana@tienda.example')
    expect(callsTo(fetch, SIGNUP)[0].json)
      .toEqual({ display_name: 'Ana', email: 'ana@tienda.example', password: PASSWORD })

    // Con el email mal escrito se vuelve al formulario, sin la contraseña.
    await userEvent.click(screen.getByRole('button', { name: /Corregir el email/ }))
    expect(screen.getByLabelText('Email')).toHaveValue('ana@tienda.example')
    expect(screen.getByLabelText('Elige una contraseña')).toHaveValue('')
  })

  it('si el registro está cerrado, dice por qué no se puede', async () => {
    renderWithApi(<Root />, fakeFetch({ ...loggedOut,
      [SIGNUP]: () => json(403, { detail: 'El registro no está abierto en esta instalación.' }) }),
    { route: '/crear-cuenta' })
    await fill()
    expect(await screen.findByRole('alert')).toHaveTextContent('no está abierto')
  })
})

describe('confirmar la cuenta', () => {
  async function confirm() {
    await userEvent.type(screen.getByLabelText('Contraseña'), PASSWORD)
    await userEvent.click(screen.getByRole('button', { name: 'Confirmar y entrar' }))
  }

  it('con el enlace y la contraseña elegida, entra', async () => {
    const fetch = fakeFetch({
      ...loggedOut,
      [CONFIRM]: () => json(201, ana),
      'GET /companies': () => json(200, []),
      'GET /company-deletions': () => json(200, []),
    })
    renderWithApi(<Root />, fetch, { route: '/confirmar-cuenta#token-de-prueba' })
    await confirm()

    expect(await screen.findByRole('heading', { name: 'Crear una empresa' })).toBeInTheDocument()
    expect(screen.getByText(/quedan 12 días/)).toBeInTheDocument()
    expect(callsTo(fetch, CONFIRM)[0].json).toEqual({ token: 'token-de-prueba', password: PASSWORD })
  })

  it('con otra contraseña lo dice y deja repetir', async () => {
    renderWithApi(<Root />, fakeFetch({ ...loggedOut,
      [CONFIRM]: () => json(401, { detail: 'Esta no es la contraseña que se eligió al crear la cuenta.' }) }),
    { route: '/confirmar-cuenta#t' })
    await confirm()
    expect(await screen.findByRole('alert')).toHaveTextContent('no es la contraseña que se eligió')
    expect(screen.getByLabelText('Contraseña')).toHaveValue('')
  })

  it('con un enlace caducado ofrece pedir otro', async () => {
    renderWithApi(<Root />, fakeFetch({ ...loggedOut,
      [CONFIRM]: () => json(404, { detail: 'Este enlace no existe, ya se ha usado o ha caducado.' }) }),
    { route: '/confirmar-cuenta#t' })
    await confirm()
    expect(await screen.findByRole('link', { name: 'Pedir otro enlace' })).toHaveAttribute('href', '/crear-cuenta')
  })

  it('sin token, explica que el enlace está incompleto', () => {
    renderWithApi(<Root />, fakeFetch(loggedOut), { route: '/confirmar-cuenta' })
    expect(screen.getByText(/Este enlace está incompleto/)).toBeInTheDocument()
  })
})

describe('la prueba, dentro de la aplicación', () => {
  const ENDED: Company['permissions'] = ['delete_company', 'export', 'manage_members', 'view']

  function show(route: string, opened: Company, user: object = ana) {
    renderWithApi(<Root />, fakeFetch({
      'GET /auth/me': () => json(200, user),
      'GET /companies': () => json(200, [opened]),
      'GET /company-deletions': () => json(200, []),
      'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
      'GET /companies/c1/imports': () => json(200, { items: [], next_cursor: null }),
      'GET /companies/c1/members': () => json(200, []),
      'GET /companies/c1/invitations': () => json(200, []),
      'GET /companies/c1/profiles': () => json(200, []),
      'GET /companies/c1/api-keys': () => json(200, []),
      'GET /companies/c1/assistant-keys': () => json(200, []),
      'GET /companies/c1/benchmark': () => json(200, { sector: null, sectors: [], month: null, by_currency: [] }),
    }), { route })
  }

  it('dice los días que quedan, y con 1 no habla en plural', async () => {
    show('/empresas/c1/ajustes', { ...company, trial: { ...active, days_left: 1 } })
    expect(await screen.findByText('Prueba: queda 1 día, hasta el 26/01/2027, 10:00.')).toBeInTheDocument()
  })

  it('una empresa sin prueba no enseña nada', async () => {
    show('/empresas/c1/ajustes', company)
    expect(await screen.findByRole('heading', { name: 'Ajustes' })).toBeInTheDocument()
    expect(screen.queryByText(/[Pp]rueba/)).not.toBeInTheDocument()
  })

  const ended: Company = { ...company, trial: over, permissions: ENDED }

  it('al acabar dice qué se puede y qué no, y no lo achaca al rol', async () => {
    show('/empresas/c1/importar', ended)
    expect(await screen.findByText(/La prueba de esta empresa terminó el 01\/12\/2026/))
      .toHaveTextContent('Puedes consultar los análisis y descargarlos, pero no importar')
    expect(screen.queryByText(/Tu rol/)).not.toBeInTheDocument()
    expect(within(screen.getByRole('navigation', { name: 'Secciones' }))
      .queryByRole('link', { name: 'Importar' })).not.toBeInTheDocument()
  })

  it('al acabar, el propietario sigue llegando a borrar la empresa', async () => {
    show('/empresas/c1/miembros', ended)
    const nav = await screen.findByRole('navigation', { name: 'Secciones' })
    await userEvent.click(within(nav).getByRole('link', { name: 'Ajustes' }))
    expect(await screen.findByRole('button', { name: /Borrar la empresa/ })).toBeInTheDocument()
    expect(screen.queryByText(/Tu rol/)).not.toBeInTheDocument()
  })

  it('a quien no puede descargar no se lo promete', async () => {
    show('/empresas/c1/importar', { ...ended, role: 'reader', permissions: ['view'] })
    expect(await screen.findByText(/La prueba de esta empresa terminó/)).not.toHaveTextContent('descargarlos')
  })

  it('al acabar no se invita, pero se ven los miembros', async () => {
    show('/empresas/c1/miembros', ended)
    expect(await screen.findByText(/ya no se puede invitar/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Invitar' })).not.toBeInTheDocument()
  })

  it('con la cuenta terminada no se ofrece crear otra empresa', async () => {
    show('/', ended, { ...ana, trial: over })
    expect(await screen.findByText(/Tu prueba terminó el/)).toHaveTextContent('Ya no puedes crear empresas')
    expect(screen.queryByRole('heading', { name: 'Crear una empresa' })).not.toBeInTheDocument()
  })
})
