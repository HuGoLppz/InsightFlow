/** Login, sesión caducada, cerrar sesión y cambiar la contraseña (D33). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import App, { SELECTED_COMPANY_KEY } from '../../App'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { openAccount, sections } from '../../test/navigation'
import { AuthGate } from './AuthGate'

const ana = { id: 'u1', email: 'ana@tienda.example', display_name: 'Ana' }
const notLoggedIn = () => json(401, { detail: 'Inicia sesión para continuar.' })
const noSales = { timezone: 'Europe/Madrid', first_day: null, last_day: null }

/** La API con la sesión de Ana abierta o cerrada; el login la abre. */
function sessionApi({ loggedIn = false, extra = {} as Record<string, (call: Call) => Response | Promise<Response>> } = {}) {
  let open = loggedIn
  return fakeFetch({
    'GET /auth/me': () => (open ? json(200, ana) : notLoggedIn()),
    'POST /auth/login': (call) => {
      const { email, password } = call.json as { email: string, password: string }
      if (email !== ana.email || password !== 'secreta') {
        return json(401, { detail: 'El email o la contraseña no son correctos.' })
      }
      open = true
      return json(200, ana)
    },
    'POST /auth/logout': () => { open = false; return new Response(null, { status: 204 }) },
    'GET /companies': () => (open ? json(200, [company]) : notLoggedIn()),
    'GET /companies/c1/indicators/coverage': () => (open ? json(200, noSales) : notLoggedIn()),
    ...extra,
  })
}

const app = () => <AuthGate><App /></AuthGate>

async function logIn(email = ana.email, password = 'secreta') {
  await userEvent.type(await screen.findByLabelText('Email'), email)
  await userEvent.type(screen.getByLabelText('Contraseña'), password)
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))
}

beforeEach(() => localStorage.clear())

describe('login', () => {
  it('sin sesión pide entrar, y al entrar abre la aplicación', async () => {
    const fetch = sessionApi()
    renderWithApi(app(), fetch)

    expect(await screen.findByRole('heading', { level: 1, name: 'Inicia sesión' })).toBeInTheDocument()
    expect(screen.getByLabelText('Contraseña')).toHaveAttribute('type', 'password')
    expect(screen.getByLabelText('Contraseña')).toHaveAttribute('autocomplete', 'current-password')
    await logIn()

    expect(await screen.findByRole('heading', { name: 'Elige una empresa' })).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /auth/login')[0].json).toEqual({ email: ana.email, password: 'secreta' })
  })

  it('con una sesión abierta entra directamente', async () => {
    renderWithApi(app(), sessionApi({ loggedIn: true }))

    expect(await screen.findByRole('heading', { name: 'Elige una empresa' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Inicia sesión' })).not.toBeInTheDocument()
  })

  it('con datos incorrectos muestra el mensaje de la API y sigue en el login', async () => {
    renderWithApi(app(), sessionApi())

    await logIn(ana.email, 'mal')

    expect(await screen.findByRole('alert')).toHaveTextContent('El email o la contraseña no son correctos.')
    expect(screen.getByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
    expect(screen.getByLabelText('Contraseña')).toHaveValue('')
  })

  it('si la sesión caduca mientras se usa, vuelve al login', async () => {
    let expired = false
    const fetch = sessionApi({
      loggedIn: true,
      extra: {
        'GET /auth/me': () => (expired ? notLoggedIn() : json(200, ana)),
        'GET /companies': () => (expired ? notLoggedIn() : json(200, [company])),
        'GET /companies/c1/indicators/coverage': () => notLoggedIn(),
      },
    })
    renderWithApi(app(), fetch)

    await userEvent.click(await screen.findByRole('link', { name: /Empresa de demostración/ }))
    expired = true

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
  })
})

describe('sesión abierta', () => {
  it('el menú de la empresa muestra quién ha entrado y cierra la sesión', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = sessionApi({ loggedIn: true })
    renderWithApi(app(), fetch)

    const account = await openAccount()
    expect(within(account).getByText('Ana')).toBeInTheDocument()
    await userEvent.click(within(account).getByRole('button', { name: 'Cerrar sesión' }))

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /auth/logout')).toHaveLength(1)
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()
  })

  it('al elegir empresa también se puede cerrar la sesión', async () => {
    const fetch = sessionApi({ loggedIn: true })
    renderWithApi(app(), fetch)

    await screen.findByRole('heading', { name: 'Elige una empresa' })
    expect(screen.getByText(/ana@tienda.example/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }))

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
  })

  it.each([
    ['dentro de una empresa', '/empresas/c1/datos/cargas'],
    ['al elegir empresa', '/'],
  ])('si no se puede cerrar la sesión, lo dice y no aparenta haberla cerrado (%s)', async (_, route) => {
    let works = false
    const fetch = sessionApi({
      loggedIn: true,
      extra: {
        'POST /auth/logout': () => (works ? new Response(null, { status: 204 }) : json(503, { detail: 'x' })),
        'GET /company-deletions': () => json(200, []),
        'GET /companies/c1/imports': () => json(200, { items: [], next_cursor: null }),
      },
    })
    renderWithApi(app(), fetch, { route })

    if (route !== '/') await openAccount()
    await userEvent.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('No se ha podido cerrar la sesión: sigue abierta.')
    expect(screen.queryByRole('heading', { name: 'Inicia sesión' })).not.toBeInTheDocument()

    works = true
    await userEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
  })

  it('si la sesión ya había caducado al cerrarla, va al login, y al entrar otra vez no queda el aviso', async () => {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const fetch = sessionApi({ loggedIn: true, extra: { 'POST /auth/logout': notLoggedIn } })
    renderWithApi(app(), fetch)

    await userEvent.click(within(await openAccount()).getByRole('button', { name: 'Cerrar sesión' }))
    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()

    await logIn()
    expect(await sections()).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('tras cerrar sesión no queda nada de la anterior en pantalla', async () => {
    let secondSession = false
    const fetch = sessionApi({
      loggedIn: true,
      // Con la sesión nueva, las empresas tardan: mientras, no puede verse la lista anterior.
      extra: { 'GET /companies': () => (secondSession ? new Promise<Response>(() => {}) : json(200, [company])) },
    })
    renderWithApi(app(), fetch)
    await screen.findByRole('link', { name: /Empresa de demostración/ })

    await userEvent.click(screen.getByRole('button', { name: 'Cerrar sesión' }))
    secondSession = true
    await logIn()

    expect(await screen.findByText('Cargando empresas…')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /Empresa de demostración/ })).not.toBeInTheDocument()
  })
})

describe('cambiar la contraseña', () => {
  function passwordApi(response: () => Response) {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    return sessionApi({ loggedIn: true, extra: { 'POST /auth/password': response } })
  }

  async function openDialog() {
    await userEvent.click(within(await openAccount()).getByRole('button', { name: 'Cambiar contraseña' }))
    return screen.getByRole('dialog', { name: 'Cambiar la contraseña' })
  }

  it('envía la actual y la nueva, y avisa de que las otras sesiones se cierran', async () => {
    const fetch = passwordApi(() => new Response(null, { status: 204 }))
    renderWithApi(app(), fetch)

    const dialog = await openDialog()
    await userEvent.type(within(dialog).getByLabelText('Contraseña actual'), 'secreta')
    await userEvent.type(within(dialog).getByLabelText('Contraseña nueva'), 'una clave nueva y larga')
    await userEvent.type(within(dialog).getByLabelText('Repite la contraseña nueva'), 'una clave nueva y larga')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cambiar contraseña' }))

    expect(await screen.findByText(/Contraseña cambiada/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /auth/password')[0].json).toEqual({ current_password: 'secreta', new_password: 'una clave nueva y larga' })
  })

  it('si las dos nuevas no coinciden, no envía nada', async () => {
    const fetch = passwordApi(() => new Response(null, { status: 204 }))
    renderWithApi(app(), fetch)

    const dialog = await openDialog()
    await userEvent.type(within(dialog).getByLabelText('Contraseña actual'), 'secreta')
    await userEvent.type(within(dialog).getByLabelText('Contraseña nueva'), 'una clave nueva y larga')
    await userEvent.type(within(dialog).getByLabelText('Repite la contraseña nueva'), 'otra distinta y larga')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cambiar contraseña' }))

    expect(within(dialog).getByRole('alert')).toHaveTextContent('Las dos contraseñas nuevas no coinciden.')
    expect(callsTo(fetch, 'POST /auth/password')).toHaveLength(0)
  })

  it('con la actual incorrecta muestra el mensaje de la API', async () => {
    const fetch = passwordApi(() => json(400, { detail: 'La contraseña actual no es correcta.' }))
    renderWithApi(app(), fetch)

    const dialog = await openDialog()
    await userEvent.type(within(dialog).getByLabelText('Contraseña actual'), 'mal')
    await userEvent.type(within(dialog).getByLabelText('Contraseña nueva'), 'una clave nueva y larga')
    await userEvent.type(within(dialog).getByLabelText('Repite la contraseña nueva'), 'una clave nueva y larga')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cambiar contraseña' }))

    await waitFor(() => expect(within(dialog).getByRole('alert'))
      .toHaveTextContent('La contraseña actual no es correcta.'))
    // Sigue con la sesión abierta: un 400 no la cierra.
    expect(screen.queryByRole('heading', { name: 'Inicia sesión' })).not.toBeInTheDocument()
  })

  it('se puede cancelar sin cambiar nada', async () => {
    const fetch = passwordApi(() => new Response(null, { status: 204 }))
    renderWithApi(app(), fetch)

    const dialog = await openDialog()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancelar' }))

    expect(screen.queryByRole('dialog', { name: 'Cambiar la contraseña' })).not.toBeInTheDocument()
    expect(callsTo(fetch, 'POST /auth/password')).toHaveLength(0)
  })
})

describe('cuenta compartida de una demo (D66)', () => {
  const demo = { ...ana, display_name: 'Demo', shared: true }
  const api = (extra = {}) => sessionApi({ loggedIn: true, extra: { 'GET /auth/me': () => json(200, demo), ...extra } })

  it('al elegir empresa no ofrece crear otra ni borrar la cuenta', async () => {
    renderWithApi(app(), api())

    await screen.findByRole('heading', { name: 'Elige una empresa' })
    expect(screen.getByRole('button', { name: 'Cerrar sesión' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Crear una empresa' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Borrar mi cuenta' })).not.toBeInTheDocument()
  })

  it('dentro, no ofrece cambiar la contraseña ni salir de la empresa', async () => {
    renderWithApi(app(), api({ 'GET /companies': () => json(200, [{ ...company, role: 'reader', permissions: ['view'] }]) }),
                  { route: '/empresas/c1/ajustes/miembros' })

    expect(within(await openAccount()).getByText('Cuenta compartida: solo consulta.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cerrar sesión' })).toBeInTheDocument()
    for (const name of ['Cambiar contraseña', 'Borrar mi cuenta', 'Salir de la empresa']) {
      expect(screen.queryByRole('button', { name })).not.toBeInTheDocument()
    }
  })
})
