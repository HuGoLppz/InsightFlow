/** «He olvidado mi contraseña» (D60) y borrar la cuenta (D62). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { Root } from '../../Root'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

const FORGOT = 'POST /auth/password/forgot'
const RESET = 'POST /auth/password/reset'
const DELETE = 'POST /auth/account/delete'
const loggedOut = { 'GET /auth/me': () => json(401, { detail: 'Inicia sesión para continuar.' }) }
const NEW = 'una clave nueva y larga'

beforeEach(() => localStorage.clear())

describe('pedir el enlace', () => {
  it('se llega desde el login y la respuesta no dice si la cuenta existe', async () => {
    const fetch = fakeFetch({ ...loggedOut, [FORGOT]: () => new Response(null, { status: 202 }) })
    renderWithApi(<Root />, fetch, { route: '/entrar' })

    await userEvent.click(await screen.findByRole('link', { name: 'He olvidado mi contraseña' }))
    await userEvent.type(screen.getByLabelText('Email'), 'ana@tienda.example')
    await userEvent.click(screen.getByRole('button', { name: 'Enviar el enlace' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Si hay una cuenta con el email ana@tienda.example')
    expect(callsTo(fetch, FORGOT)[0].json).toEqual({ email: 'ana@tienda.example' })
  })

  it('si la instalación no envía correos, lo dice', async () => {
    renderWithApi(<Root />, fakeFetch({ ...loggedOut,
      [FORGOT]: () => json(503, { detail: 'Esta instalación no puede enviar correos.' }) }), { route: '/olvide' })

    await userEvent.type(screen.getByLabelText('Email'), 'ana@tienda.example')
    await userEvent.click(screen.getByRole('button', { name: 'Enviar el enlace' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('no puede enviar correos')
  })
})

describe('elegir otra contraseña', () => {
  async function fill(first: string, second = first) {
    await userEvent.type(screen.getByLabelText('Contraseña nueva'), first)
    await userEvent.type(screen.getByLabelText('Repite la contraseña nueva'), second)
    await userEvent.click(screen.getByRole('button', { name: 'Cambiar contraseña' }))
  }

  it('envía el token en el cuerpo y manda a entrar con la nueva', async () => {
    const fetch = fakeFetch({ ...loggedOut, [RESET]: () => new Response(null, { status: 204 }) })
    renderWithApi(<Root />, fetch, { route: '/restablecer#token-de-prueba' })

    expect(screen.getByLabelText('Contraseña nueva')).toHaveAccessibleDescription(/Al menos 12 caracteres/)
    await fill(NEW)

    expect(await screen.findByRole('heading', { name: 'Contraseña cambiada' })).toBeInTheDocument()
    expect(callsTo(fetch, RESET)[0].json).toEqual({ token: 'token-de-prueba', password: NEW })
    expect(screen.getByRole('link', { name: 'Volver a iniciar sesión' })).toBeInTheDocument()
  })

  it('si no coinciden, no envía nada', async () => {
    const fetch = fakeFetch(loggedOut)
    renderWithApi(<Root />, fetch, { route: '/restablecer#t' })
    await fill(NEW, 'otra distinta y larga')

    expect(await screen.findByRole('alert')).toHaveTextContent('no coinciden')
    expect(callsTo(fetch, RESET)).toHaveLength(0)
  })

  it('con un enlace caducado, lo dice y ofrece pedir otro', async () => {
    renderWithApi(<Root />, fakeFetch({ ...loggedOut,
      [RESET]: () => json(404, { detail: 'Este enlace no existe, ya se ha usado o ha caducado.' }) }),
    { route: '/restablecer#t' })
    await fill(NEW)

    expect(await screen.findByRole('alert')).toHaveTextContent('ha caducado')
    expect(screen.getByRole('link', { name: 'Pedir otro enlace' })).toHaveAttribute('href', '/olvide')
  })

  it('sin token, explica que el enlace está incompleto', () => {
    renderWithApi(<Root />, fakeFetch(loggedOut), { route: '/restablecer' })
    expect(screen.getByText(/Este enlace está incompleto/)).toBeInTheDocument()
  })
})

describe('borrar la cuenta', () => {
  const user = { id: 'u1', email: 'ana@tienda.example', display_name: 'Ana' }
  function api(answer: () => Response) {
    let open = true
    return fakeFetch({
      'GET /auth/me': () => (open ? json(200, user) : json(401, { detail: 'Inicia sesión.' })),
      'GET /companies': () => json(200, [company]),
      'GET /company-deletions': () => json(200, []),
      [DELETE]: () => { const response = answer(); open = !response.ok; return response },
    })
  }
  async function ask() {
    await userEvent.click(await screen.findByRole('button', { name: 'Borrar mi cuenta' }, { timeout: 4000 }))
    const dialog = screen.getByRole('dialog', { name: '¿Borrar tu cuenta?' })
    expect(within(dialog).getByRole('button', { name: 'Borrar mi cuenta' })).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText('Tu contraseña'), 'secreta')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Borrar mi cuenta' }))
    return dialog
  }

  it('pide la contraseña y, al borrarla, vuelve al login', async () => {
    const fetch = api(() => new Response(null, { status: 204 }))
    renderWithApi(<Root />, fetch)
    await ask()

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
    expect(callsTo(fetch, DELETE)[0].json).toEqual({ password: 'secreta' })
  })

  it('si es el único propietario de una empresa, dice por qué no se puede', async () => {
    renderWithApi(<Root />, api(() => json(409, { detail: 'Eres el único propietario de «Tienda».' })))
    const dialog = await ask()
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('único propietario')
  })
})
