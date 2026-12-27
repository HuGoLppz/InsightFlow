/** Verificación en dos pasos (D95): el código al entrar, activarla y desactivarla. */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import '../../App'
import { Root } from '../../Root'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

const LOGIN = 'POST /auth/login'
const CODE = 'POST /auth/login/code'
const SETUP = 'POST /auth/two-factor/setup'
const ENABLE = 'POST /auth/two-factor/enable'
const DISABLE = 'POST /auth/two-factor/disable'

const ana = {
  id: 'u1', email: 'ana@tienda.example', display_name: 'Ana', shared: false,
  two_factor_available: true, two_factor_enabled: false, recovery_codes_left: 0,
}
const withIt = { ...ana, two_factor_enabled: true, recovery_codes_left: 10 }

type Routes = Record<string, (call: Call) => Response | Promise<Response>>

function api(extra: Routes, { user = ana, loggedIn = false } = {}) {
  const session = { user, open: loggedIn }
  const fetch = fakeFetch({
    'GET /auth/me': () => (session.open ? json(200, session.user) : json(401, { detail: 'Inicia sesión para continuar.' })),
    [LOGIN]: () => json(202, { challenge: 'resguardo' }),
    'GET /companies': () => json(200, [company]),
    'GET /company-deletions': () => json(200, []),
    'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
    ...extra,
  })
  return { fetch, session }
}

beforeEach(() => localStorage.clear())

describe('el código al entrar', () => {
  async function password() {
    await userEvent.type(await screen.findByLabelText('Email'), ana.email)
    await userEvent.type(screen.getByLabelText('Contraseña'), 'secreta')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))
  }

  it('tras la contraseña pide el código, y con él abre la aplicación', async () => {
    const { fetch, session } = api({ [CODE]: () => { session.open = true; return json(200, withIt) } })
    renderWithApi(<Root />, fetch, { route: '/entrar' })
    await password()

    expect(await screen.findByRole('heading', { level: 1, name: 'Escribe tu código' })).toBeInTheDocument()
    const code = screen.getByLabelText('Código de 6 cifras')
    expect(code).toHaveFocus()
    expect(code).toHaveAttribute('autocomplete', 'one-time-code')
    expect(code).toHaveAttribute('inputmode', 'numeric')
    await userEvent.type(code, '123456')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('heading', { name: 'Elige una empresa' })).toBeInTheDocument()
    expect(callsTo(fetch, CODE)[0].json).toEqual({ challenge: 'resguardo', code: '123456' })
  })

  it('con un código equivocado lo dice, lo borra y deja probar otra vez', async () => {
    const { fetch } = api({ [CODE]: () => json(401, { detail: 'El código no es correcto.' }) })
    renderWithApi(<Root />, fetch, { route: '/entrar' })
    await password()
    await userEvent.type(await screen.findByLabelText('Código de 6 cifras'), '000000')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('El código no es correcto.')
    expect(screen.getByLabelText('Código de 6 cifras')).toHaveValue('')
  })

  it('sin el móvil se entra con un código de recuperación', async () => {
    const { fetch, session } = api({ [CODE]: () => { session.open = true; return json(200, withIt) } })
    renderWithApi(<Root />, fetch, { route: '/entrar' })
    await password()

    await userEvent.click(await screen.findByRole('button', { name: 'No tengo el móvil a mano' }))
    await userEvent.type(screen.getByLabelText('Código de recuperación'), 'ABCD-EFGH-IJKL-MNOP')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('heading', { name: 'Elige una empresa' })).toBeInTheDocument()
    expect(callsTo(fetch, CODE)[0].json).toEqual({ challenge: 'resguardo', code: 'ABCD-EFGH-IJKL-MNOP' })
  })

  it('si tarda demasiado, vuelve a pedir la contraseña y explica por qué', async () => {
    const { fetch } = api({ [CODE]: () => json(404, { detail: 'ha pasado demasiado tiempo: vuelve a escribir tu contraseña' }) })
    renderWithApi(<Root />, fetch, { route: '/entrar' })
    await password()
    await userEvent.type(await screen.findByLabelText('Código de 6 cifras'), '123456')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Ha pasado demasiado tiempo')
    expect(screen.getByLabelText('Contraseña')).toHaveValue('')
  })

  it('también al aceptar una invitación', async () => {
    const { fetch, session } = api({
      'POST /invitations/info': () => json(200, {
        company_id: 'c1', company_name: company.name, email: ana.email, role: 'reader',
        expires_at: '2027-01-03T09:00:00Z',
      }),
      'POST /invitations/accept': () => json(202, { challenge: 'resguardo' }),
      [CODE]: () => { session.open = true; return json(200, withIt) },
    })
    renderWithApi(<Root />, fetch, { route: '/invitacion#token' })
    await userEvent.click(await screen.findByRole('button', { name: 'Ya tengo cuenta' }))
    await userEvent.type(screen.getByLabelText('Contraseña'), 'secreta')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar y aceptar' }))
    await userEvent.type(await screen.findByLabelText('Código de 6 cifras'), '123456')
    await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('navigation', { name: 'Secciones' })).toBeInTheDocument()
    expect(callsTo(fetch, CODE)[0].json).toEqual({ challenge: 'resguardo', code: '123456' })
  })
})

describe('en el menú de la sesión', () => {
  const codes = Array.from({ length: 10 }, (_, i) => `ABCD-EFGH-IJKL-MNO${'ABCDEFGHIJ'[i]}`)

  async function open() {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const sidebar = await screen.findByRole('complementary')
    await userEvent.click(within(sidebar).getByRole('button', { name: 'Verificación en dos pasos' }))
    return screen.getByRole('dialog', { name: 'Verificación en dos pasos' })
  }

  function show(extra: Routes, user = ana) {
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    const { fetch, session } = api(extra, { user, loggedIn: true })
    renderWithApi(<Root />, fetch)
    return { fetch, session }
  }

  it('se activa con la contraseña y un primer código, y enseña los de recuperación', async () => {
    userEvent.setup()       // Con su portapapeles, para leer lo que se copia.
    const { fetch, session } = show({
      [SETUP]: () => json(200, { qr: 'data:image/svg+xml,x', secret: 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ' }),
      [ENABLE]: () => { session.user = withIt; return json(200, { recovery_codes: codes }) },
    })
    const dialog = await open()
    await userEvent.type(within(dialog).getByLabelText('Tu contraseña'), 'secreta')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Continuar' }))

    expect(await within(dialog).findByRole('img', { name: /Código QR/ })).toHaveAttribute('src', 'data:image/svg+xml,x')
    expect(within(dialog).getByText('GEZD GNBV GY3T QOJQ GEZD GNBV GY3T QOJQ')).toBeInTheDocument()
    await userEvent.type(within(dialog).getByLabelText('Código de 6 cifras'), '123456')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Activar' }))

    const list = await within(dialog).findByRole('list', { name: 'Códigos de recuperación' })
    expect(within(list).getAllByRole('listitem').map((li) => li.textContent)).toEqual(codes)
    expect(callsTo(fetch, SETUP)[0].json).toEqual({ password: 'secreta' })
    expect(callsTo(fetch, ENABLE)[0].json).toEqual({ code: '123456' })

    await userEvent.click(within(dialog).getByRole('button', { name: 'Copiar los códigos' }))
    expect(await navigator.clipboard.readText()).toBe(codes.join('\n'))
    await userEvent.click(within(dialog).getByRole('button', { name: 'Ya los he guardado' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Verificación en dos pasos activada')
  })

  it('con un código equivocado no se activa y se puede repetir', async () => {
    show({
      [SETUP]: () => json(200, { qr: 'data:image/svg+xml,x', secret: 'GEZDGNBV' }),
      [ENABLE]: () => json(400, { detail: 'El código no es correcto.' }),
    })
    const dialog = await open()
    await userEvent.type(within(dialog).getByLabelText('Tu contraseña'), 'secreta')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Continuar' }))
    await userEvent.type(await within(dialog).findByLabelText('Código de 6 cifras'), '000000')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Activar' }))

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('El código no es correcto.')
    expect(within(dialog).getByLabelText('Código de 6 cifras')).toHaveValue('')
  })

  it('activada, dice cuántos códigos quedan y se desactiva con la contraseña', async () => {
    const { fetch, session } = show(
      { [DISABLE]: () => { session.user = ana; return new Response(null, { status: 204 }) } },
      { ...withIt, recovery_codes_left: 2 })
    const dialog = await open()
    expect(within(dialog).getByText(/Te quedan 2 códigos de recuperación/)).toBeInTheDocument()

    await userEvent.type(within(dialog).getByLabelText('Tu contraseña'), 'secreta')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Desactivar' }))

    expect(await screen.findByText('Verificación en dos pasos desactivada.')).toBeInTheDocument()
    expect(callsTo(fetch, DISABLE)[0].json).toEqual({ password: 'secreta' })
  })

  it.each([
    ['la instalación no la ofrece', { ...ana, two_factor_available: false }],
    ['es la cuenta compartida (D66)', { ...ana, two_factor_available: false, shared: true }],
  ])('no aparece si %s', async (_, user) => {
    show({}, user)
    const sidebar = await screen.findByRole('complementary')
    expect(within(sidebar).queryByRole('button', { name: 'Verificación en dos pasos' })).not.toBeInTheDocument()
  })

  it('aparece si la tiene activada aunque la instalación ya no la ofrezca: hay que poder quitarla', async () => {
    show({}, { ...withIt, two_factor_available: false })
    expect(await open()).toBeInTheDocument()
  })
})
