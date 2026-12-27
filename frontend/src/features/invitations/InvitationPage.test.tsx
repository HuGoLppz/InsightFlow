/** Gestión de miembros, tarea 4: la página para aceptar una invitación (D44). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { SELECTED_COMPANY_KEY } from '../../App'
import type { Company, InvitationInfo } from '../../api/types'
import { Root } from '../../Root'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { renderWithApi } from '../../test/render'

const info: InvitationInfo = {
  company_id: 'c9', company_name: 'Tienda Norte', email: 'bea@example.com', role: 'analyst',
  expires_at: '2026-12-27T10:00:00Z',
}
const bea = { id: 'u9', email: 'bea@example.com', display_name: 'Bea' }
const tiendaNorte: Company = {
  id: 'c9', name: 'Tienda Norte', timezone: 'Europe/Madrid', week_start: 0, year_start_month: 1, role: 'analyst',
  analysts_can_import: false, permissions: ['view'], trial: null, is_example: false,
}
const NOT_FOUND = { detail: 'esta invitación no existe, ya se ha usado o ha caducado' }

function routes(extra: Record<string, (call: Call) => Response> = {}) {
  return {
    'POST /invitations/info': () => json(200, info),
    // Después de aceptar, la aplicación entra en la empresa.
    'GET /companies': () => json(200, [tiendaNorte]),
    ...extra,
  }
}

describe('página para aceptar una invitación', () => {
  it('sin sesión, enseña a qué empresa invita y con qué rol; el token va en el cuerpo', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<Root />, fetch, { route: '/invitacion#el-token' })

    expect(await screen.findByRole('heading', { name: 'Invitación a Tienda Norte' })).toBeInTheDocument()
    expect(screen.getByText(/Te invitan como Analista/)).toHaveTextContent('bea@example.com')
    expect(callsTo(fetch, 'POST /invitations/info')[0].json).toEqual({ token: 'el-token' })
    // Es pública: no pregunta quién ha entrado ni enseña el login.
    expect(callsTo(fetch, 'GET /auth/me')).toHaveLength(0)
    expect(screen.queryByRole('heading', { name: 'Inicia sesión' })).not.toBeInTheDocument()
  })

  it('crea la cuenta y entra en la empresa', async () => {
    const user = userEvent.setup()
    const fetch = fakeFetch(routes({ 'POST /invitations/register': () => json(201, bea) }))
    renderWithApi(<Root />, fetch, { route: '/invitacion#el-token' })

    const form = await screen.findByRole('form', { name: 'Crear mi cuenta' })
    await user.type(within(form).getByLabelText('Tu nombre'), 'Bea')
    await user.type(within(form).getByLabelText('Elige una contraseña'), 'una clave suya y larga')
    await user.click(within(form).getByRole('button', { name: 'Crear mi cuenta y entrar' }))

    expect(callsTo(fetch, 'POST /invitations/register')[0].json)
      .toEqual({ token: 'el-token', display_name: 'Bea', password: 'una clave suya y larga' })
    expect(await screen.findByRole('navigation', { name: 'Secciones' })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBe('c9')
    // La sesión es la nueva: no hace falta preguntar quién ha entrado.
    expect(callsTo(fetch, 'GET /auth/me')).toHaveLength(0)
  })

  it('con una cuenta que ya existe, entra con su contraseña y acepta', async () => {
    const user = userEvent.setup()
    const fetch = fakeFetch(routes({ 'POST /invitations/accept': () => json(200, bea) }))
    renderWithApi(<Root />, fetch, { route: '/invitacion#el-token' })

    await user.click(await screen.findByRole('button', { name: 'Ya tengo cuenta' }))
    const form = screen.getByRole('form', { name: 'Entrar con mi cuenta' })
    expect(form).toHaveTextContent('bea@example.com')
    await user.type(within(form).getByLabelText('Contraseña'), 'una clave suya y larga')
    await user.click(within(form).getByRole('button', { name: 'Entrar y aceptar' }))

    expect(callsTo(fetch, 'POST /invitations/accept')[0].json).toEqual({ token: 'el-token', password: 'una clave suya y larga' })
    expect(await screen.findByRole('navigation', { name: 'Secciones' })).toBeInTheDocument()
  })

  it('con la contraseña equivocada, lo dice y la borra', async () => {
    const user = userEvent.setup()
    const fetch = fakeFetch(routes({
      'POST /invitations/accept': () => json(401, { detail: 'email o contraseña incorrectos' }),
    }))
    renderWithApi(<Root />, fetch, { route: '/invitacion#el-token' })

    await user.click(await screen.findByRole('button', { name: 'Ya tengo cuenta' }))
    const form = screen.getByRole('form', { name: 'Entrar con mi cuenta' })
    await user.type(within(form).getByLabelText('Contraseña'), 'otra')
    await user.click(within(form).getByRole('button', { name: 'Entrar y aceptar' }))

    expect(await within(form).findByRole('alert')).toHaveTextContent('Email o contraseña incorrectos')
    expect(within(form).getByLabelText('Contraseña')).toHaveValue('')
  })

  it('si el email ya tiene cuenta, pasa a entrar con ella y lo explica', async () => {
    const user = userEvent.setup()
    const fetch = fakeFetch(routes({
      'POST /invitations/register': () => json(409, {
        detail: 'ya hay una cuenta con este email: para aceptar la invitación, entra con tu contraseña',
      }),
    }))
    renderWithApi(<Root />, fetch, { route: '/invitacion#el-token' })

    const form = await screen.findByRole('form', { name: 'Crear mi cuenta' })
    await user.type(within(form).getByLabelText('Tu nombre'), 'Bea')
    await user.type(within(form).getByLabelText('Elige una contraseña'), 'una clave suya y larga')
    await user.click(within(form).getByRole('button', { name: 'Crear mi cuenta y entrar' }))

    const login = await screen.findByRole('form', { name: 'Entrar con mi cuenta' })
    expect(within(login).getByRole('status')).toHaveTextContent('Ya hay una cuenta con este email')
    expect(within(login).getByLabelText('Contraseña')).toHaveValue('')
  })

  it('un enlace que no sirve lo dice y no enseña ningún formulario', async () => {
    renderWithApi(<Root />, fakeFetch(routes({ 'POST /invitations/info': () => json(404, NOT_FOUND) })),
                  { route: '/invitacion#usado' })

    expect(await screen.findByRole('alert'))
      .toHaveTextContent('Esta invitación no existe, ya se ha usado o ha caducado')
    expect(screen.getByText(/pide a quien te invitó/)).toBeInTheDocument()
    expect(screen.queryByRole('form')).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir a InsightFlow' })).toHaveAttribute('href', '/')
  })

  it('sin token en la dirección, ni pregunta a la API', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<Root />, fetch, { route: '/invitacion' })

    expect(await screen.findByText(/Este enlace está incompleto/)).toBeInTheDocument()
    expect(fetch.calls).toHaveLength(0)
  })

  it('el resto de la aplicación sigue pidiendo sesión', async () => {
    renderWithApi(<Root />, fakeFetch({ 'GET /auth/me': () => json(401, { detail: 'sin sesión' }) }),
                  { route: '/empresas/c1' })

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
  })
})
