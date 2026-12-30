/** Gestión de miembros, tarea 3: la pantalla «Miembros» (D45 y D46). */

import { fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App, { SELECTED_COMPANY_KEY } from '../../App'
import type { CreatedInvitation, Invitation, Member } from '../../api/types'
import { callsTo, fakeFetch, json, later, type Call } from '../../test/fakeApi'
import { company, otherCompany } from '../../test/fixtures'
import { settled } from '../../test/focus'
import { renderWithApi } from '../../test/render'
import { pagesOf, support } from '../../test/navigation'
import { AuthGate } from '../auth/AuthGate'

const app = () => <AuthGate><App /></AuthGate>
const me = { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }

function member(id: string, display_name: string, role: Member['role']): Member {
  return { user_id: id, email: `${display_name.toLowerCase()}@example.com`, display_name, role,
           joined_at: '2026-12-01T10:00:00Z' }
}

const olga = member('u1', 'Olga', 'owner')
const ana = member('u2', 'Ana', 'analyst')
const noContent = () => new Response(null, { status: 204 })

function routes(members: Member[] = [olga, ana], extra: Record<string, (call: Call) => Response | Promise<Response>> = {},
                companies = [company]) {
  return {
    'GET /companies': () => json(200, companies),
    'GET /auth/me': () => json(200, me),
    'GET /companies/c1/members': () => json(200, members),
    'GET /companies/c1/invitations': () => json(200, []),
    ...extra,
  }
}

const row = async (name: RegExp) =>
  within(await screen.findByRole('table', { name: 'Miembros' })).getByRole('row', { name })

describe('pantalla «Miembros» del propietario', () => {
  it('lista los miembros con su rol; la fila propia se marca y no se puede quitar', async () => {
    renderWithApi(app(), fakeFetch(routes()), { route: '/empresas/c1/ajustes/miembros' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Miembros' })).toBeInTheDocument()
    const anaRow = await row(/Ana/)
    expect(anaRow).toHaveTextContent('ana@example.com')
    expect(within(anaRow).getByRole('combobox', { name: 'Rol de Ana' })).toHaveValue('analyst')
    expect(within(anaRow).getByRole('button', { name: 'Quitar a Ana' })).toBeInTheDocument()

    const ownRow = await row(/Olga/)
    expect(ownRow).toHaveTextContent('(tú)')
    expect(within(ownRow).queryByRole('button', { name: /Quitar/ })).not.toBeInTheDocument()
    expect(within(await pagesOf('Ajustes')).getByRole('link', { name: 'Miembros' })).toHaveAttribute('aria-current', 'page')
  })

  it('con la sesión caducada lleva al login, no a un error', async () => {
    let expired = false
    const notLoggedIn = () => json(401, { detail: 'Inicia sesión para continuar.' })
    const last = later()
    renderWithApi(app(), fakeFetch(routes(undefined, {
      'GET /auth/me': () => (expired ? last.wait(notLoggedIn) : json(200, me)),
      'GET /companies/c1/members': () => (expired ? notLoggedIn() : json(200, [olga, ana])),
      'GET /companies/c1/invitations': () => (expired ? notLoggedIn() : json(200, [])),
      'GET /companies/c1/profiles': () => json(200, []),
      'GET /profile-templates': () => json(200, []),
    })), { route: '/empresas/c1/datos/importar' })
    await screen.findByRole('navigation', { name: 'Secciones' })

    await userEvent.click(within(await support()).getByRole('link', { name: 'Ajustes' }))
    expired = true
    await userEvent.click(within(await pagesOf('Ajustes')).getByRole('link', { name: 'Miembros' }))
    await screen.findByRole('heading', { name: 'Inicia sesión' })
    last.arrive()
    await settled()

    expect(screen.getByRole('heading', { name: 'Inicia sesión' })).toBeInTheDocument()
  })

  it('cambia el rol de un miembro', async () => {
    let members = [olga, ana]
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies/c1/members': () => json(200, members),
      'PATCH /companies/c1/members/u2': (call) => {
        members = [olga, { ...ana, role: (call.json as { role: Member['role'] }).role }]
        return json(200, members[1])
      },
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.selectOptions(within(await row(/Ana/)).getByRole('combobox', { name: 'Rol de Ana' }), 'admin')

    // Elegir no cambia nada: antes dice qué podrá hacer y se confirma (D135).
    const dialog = await screen.findByRole('dialog', { name: '¿Cambiar el rol de Ana?' })
    expect(dialog).toHaveTextContent(/Pasará de .* a Administrador\. Ve y descarga los datos, importa/)
    expect(callsTo(fetch, 'PATCH /companies/c1/members/u2')).toHaveLength(0)
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cambiar el rol' }))

    expect(callsTo(fetch, 'PATCH /companies/c1/members/u2')[0].json).toEqual({ role: 'admin' })
    expect(await screen.findByText('Ana ahora es Administrador.')).toBeInTheDocument()
    expect(within(await row(/Ana/)).getByRole('combobox', { name: 'Rol de Ana' })).toHaveValue('admin')
  })

  it('si la API no deja cambiar el rol, lo explica y el rol no cambia', async () => {
    const fetch = fakeFetch(routes(undefined, {
      'PATCH /companies/c1/members/u1': () => json(409, {
        detail: 'la empresa se quedaría sin propietario: antes, haz propietario a otra persona de la empresa',
      }),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    const select = within(await row(/Olga/)).getByRole('combobox', { name: 'Rol de Olga' })
    await userEvent.selectOptions(select, 'reader')
    await userEvent.click(await screen.findByRole('button', { name: 'Cambiar el rol' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('La empresa se quedaría sin propietario')
    expect(select).toHaveValue('owner')
  })

  it('si no se confirma, el rol sigue igual', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })
    const select = within(await row(/Ana/)).getByRole('combobox', { name: 'Rol de Ana' })
    const before = (select as HTMLSelectElement).value
    await userEvent.selectOptions(select, 'admin')
    await userEvent.click(await screen.findByRole('button', { name: 'Cancelar' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(select).toHaveValue(before)
    expect(callsTo(fetch, 'PATCH /companies/c1/members/u2')).toHaveLength(0)
  })

  it('al cambiarse su propio rol, vuelve a pedir sus empresas', async () => {
    const fetch = fakeFetch(routes([olga, member('u3', 'Bea', 'owner')], {
      'PATCH /companies/c1/members/u1': () => json(200, { ...olga, role: 'admin' }),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.selectOptions(within(await row(/Olga/)).getByRole('combobox', { name: 'Rol de Olga' }), 'admin')
    expect(await screen.findByRole('dialog')).toHaveTextContent('Es tu propio rol')
    await userEvent.click(screen.getByRole('button', { name: 'Cambiar el rol' }))

    await screen.findByText('Olga ahora es Administrador.')
    expect(callsTo(fetch, 'GET /companies').length).toBe(2)
  })

  it('quita a un miembro tras confirmarlo en una ventana', async () => {
    let members = [olga, ana]
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies/c1/members': () => json(200, members),
      'DELETE /companies/c1/members/u2': () => { members = [olga]; return noContent() },
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.click(within(await row(/Ana/)).getByRole('button', { name: 'Quitar a Ana' }))
    const dialog = screen.getByRole('dialog', { name: 'Quitar a Ana de la empresa' })
    expect(dialog).toHaveTextContent('Empresa de demostración')
    expect(dialog).toHaveTextContent('Su cuenta no se borra')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancelar' }))
    expect(callsTo(fetch, 'DELETE /companies/c1/members/u2')).toHaveLength(0)

    await userEvent.click(within(await row(/Ana/)).getByRole('button', { name: 'Quitar a Ana' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Quitar de la empresa' }))

    expect(await screen.findByText('Ana ya no es miembro de la empresa.')).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(within(screen.getByRole('table', { name: 'Miembros' })).queryByText('Ana')).not.toBeInTheDocument()
  })
})

describe('los analistas pueden importar (D47 a D49)', () => {
  it('el propietario activa el ajuste y la empresa se vuelve a pedir', async () => {
    let companies = [company]
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies': () => json(200, companies),
      'PATCH /companies/c1': (call) => {
        const { analysts_can_import } = call.json as { analysts_can_import: boolean }
        companies = [{ ...company, analysts_can_import }]
        return json(200, companies[0])
      },
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    const box = await screen.findByRole('checkbox', { name: 'Los analistas pueden importar' })
    expect(box).not.toBeChecked()
    expect(screen.getByText(/No podrán revertir cargas ni crear o corregir perfiles/)).toBeInTheDocument()
    await userEvent.click(box)

    expect(callsTo(fetch, 'PATCH /companies/c1')[0].json).toEqual({ analysts_can_import: true })
    expect(await screen.findByRole('status')).toHaveTextContent('Los analistas ya pueden importar')
    expect(screen.getByRole('checkbox', { name: 'Los analistas pueden importar' })).toBeChecked()
    expect(callsTo(fetch, 'GET /companies').length).toBeGreaterThan(1)
  })

  it('la casilla no vuelve atrás mientras se vuelve a pedir la empresa', async () => {
    // La segunda petición de las empresas no responde: la casilla debe seguir marcada.
    let calls = 0
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies': () => (++calls === 1 ? json(200, [company]) : new Promise<Response>(() => {})),
      'PATCH /companies/c1': () => json(200, { ...company, analysts_can_import: true }),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.click(await screen.findByRole('checkbox', { name: 'Los analistas pueden importar' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Los analistas ya pueden importar')
    expect(screen.getByRole('checkbox', { name: 'Los analistas pueden importar' })).toBeChecked()
  })

  it('la casilla cambia en el mismo clic, sin esperar a que se guarde', async () => {
    const fetch = fakeFetch(routes(undefined, {
      'PATCH /companies/c1': () => new Promise<Response>(() => {}),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    const box = await screen.findByRole('checkbox', { name: 'Los analistas pueden importar' })
    fireEvent.click(box)
    expect(box).toBeChecked()
  })

  it('si no se puede guardar, la casilla vuelve a como estaba', async () => {
    const fetch = fakeFetch(routes(undefined, {
      'PATCH /companies/c1': () => json(403, { detail: 'no' }),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.click(await screen.findByRole('checkbox', { name: 'Los analistas pueden importar' }))

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Los analistas pueden importar' })).not.toBeChecked()
  })

  it('lo desactiva', async () => {
    const allowing = { ...company, analysts_can_import: true }
    const fetch = fakeFetch(routes(undefined, {
      'PATCH /companies/c1': () => json(200, company),
    }, [allowing]))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.click(await screen.findByRole('checkbox', { name: 'Los analistas pueden importar' }))

    expect(callsTo(fetch, 'PATCH /companies/c1')[0].json).toEqual({ analysts_can_import: false })
    expect(await screen.findByRole('status')).toHaveTextContent('Los analistas ya no pueden importar')
  })

  it('muestra el error de la API', async () => {
    const fetch = fakeFetch(routes(undefined, {
      'PATCH /companies/c1': () => json(403, { detail: 'el rol «admin» no permite gestionar los miembros en esta empresa' }),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.click(await screen.findByRole('checkbox', { name: 'Los analistas pueden importar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('no permite gestionar los miembros')
  })

  it('quien no es propietario no ve el ajuste', async () => {
    const admin = { ...company, role: 'admin' as const,
                    permissions: company.permissions.filter((p) => p !== 'manage_members') }
    renderWithApi(app(), fakeFetch(routes(undefined, {}, [admin])), { route: '/empresas/c1/ajustes/miembros' })

    expect(await screen.findByText(/Solo el propietario de la empresa ve y gestiona sus miembros/))
      .toBeInTheDocument()
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })
})

describe('salir de la empresa', () => {
  it('quien no es propietario no ve la lista, pero puede salir', async () => {
    const reader = { ...otherCompany, id: 'c1' }
    let companies = [reader]
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies': () => json(200, companies),
      'DELETE /companies/c1/membership': () => { companies = []; return noContent() },
    }, [reader]))
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    expect(await screen.findByText(/Solo el propietario de la empresa ve y gestiona sus miembros/))
      .toHaveTextContent('Tu rol es Lector')
    expect(screen.queryByRole('table', { name: 'Miembros' })).not.toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/members')).toHaveLength(0)
    expect(callsTo(fetch, 'GET /companies/c1/invitations')).toHaveLength(0)
    expect(screen.queryByRole('heading', { name: 'Invitar a una persona' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Salir de la empresa' }))
    const dialog = screen.getByRole('dialog', { name: 'Salir de Tienda del barrio' })
    expect(dialog).toHaveTextContent('Dejarás de ver sus datos')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Salir de la empresa' }))

    // Vuelve a elegir empresa, y la que dejó ya no se recuerda.
    expect(await screen.findByRole('heading', { name: 'Crear una empresa' })).toBeInTheDocument()
    expect(callsTo(fetch, 'DELETE /companies/c1/membership')).toHaveLength(1)
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()
  })

  it('el último propietario no puede salir: lo explica en la ventana', async () => {
    const fetch = fakeFetch(routes(undefined, {
      'DELETE /companies/c1/membership': () => json(409, {
        detail: 'la empresa se quedaría sin propietario: antes, haz propietario a otra persona de la empresa',
      }),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    await userEvent.click(await screen.findByRole('button', { name: 'Salir de la empresa' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Salir de la empresa' }))

    expect(await within(screen.getByRole('dialog')).findByRole('alert'))
      .toHaveTextContent('La empresa se quedaría sin propietario')
  })

  it('todos los roles llegan a «Miembros» desde el menú', async () => {
    const reader = { ...otherCompany, id: 'c1' }
    renderWithApi(app(), fakeFetch(routes(undefined, {}, [reader])), { route: '/empresas/c1/ajustes/miembros' })

    // La lista solo la ve el propietario; salir de la empresa, todos.
    expect(within(await support()).getByRole('link', { name: 'Ajustes' })).toHaveAttribute('href', '/empresas/c1/ajustes/miembros')
  })
})

function invitation(id: string, email: string, role: Member['role'], expired = false): Invitation {
  return { id, email, role, invited_by_name: 'Olga', created_at: '2026-12-20T10:00:00Z',
           expires_at: '2026-12-27T10:00:00Z', expired }
}

describe('invitar (D44)', () => {
  it('invita con un email y un rol, y enseña el enlace para copiarlo', async () => {
    const user = userEvent.setup()
    let pending: Invitation[] = []
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies/c1/invitations': () => json(200, pending),
      'POST /companies/c1/invitations': (call) => {
        const { email, role } = call.json as { email: string, role: Member['role'] }
        const created: CreatedInvitation = { ...invitation('i1', email, role), token: 'token-de-prueba',
                                             email_status: 'not_configured' }
        pending = [created]
        return json(201, created)
      },
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    const form = await screen.findByRole('form', { name: 'Invitar a una persona' })
    // Por defecto, el rol con menos permisos.
    expect(within(form).getByRole('combobox', { name: 'Rol' })).toHaveValue('reader')
    await user.type(within(form).getByRole('textbox', { name: 'Email' }), 'bea@example.com')
    await user.selectOptions(within(form).getByRole('combobox', { name: 'Rol' }), 'analyst')
    await user.click(within(form).getByRole('button', { name: 'Invitar' }))

    expect(callsTo(fetch, 'POST /companies/c1/invitations')[0].json)
      .toEqual({ email: 'bea@example.com', role: 'analyst' })
    const link = `${window.location.origin}/invitacion#token-de-prueba`
    expect(await screen.findByRole('textbox', { name: 'Enlace de la invitación' })).toHaveValue(link)
    expect(screen.getByText(/Solo se muestra ahora/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Copiar enlace' }))
    expect(await navigator.clipboard.readText()).toBe(link)
    expect(await screen.findByText('Enlace copiado.')).toBeInTheDocument()

    // Ya está entre las pendientes, y el formulario queda listo para otra.
    expect(within(await screen.findByRole('table', { name: 'Invitaciones pendientes' }))
      .getByRole('row', { name: /bea@example.com/ })).toHaveTextContent('Analista')
    expect(within(form).getByRole('textbox', { name: 'Email' })).toHaveValue('')
  })

  it('si la persona ya es miembro, lo explica', async () => {
    const user = userEvent.setup()
    const fetch = fakeFetch(routes(undefined, {
      'POST /companies/c1/invitations': () => json(409, { detail: 'esta persona ya es miembro de la empresa' }),
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    const form = await screen.findByRole('form', { name: 'Invitar a una persona' })
    await user.type(within(form).getByRole('textbox', { name: 'Email' }), 'ana@example.com')
    await user.click(within(form).getByRole('button', { name: 'Invitar' }))

    expect(await within(form).findByRole('alert')).toHaveTextContent('Esta persona ya es miembro de la empresa')
    expect(screen.queryByRole('textbox', { name: 'Enlace de la invitación' })).not.toBeInTheDocument()
  })

  it('lista las pendientes, marca las caducadas y deja revocarlas', async () => {
    const user = userEvent.setup()
    let pending = [invitation('i1', 'bea@example.com', 'admin'), invitation('i2', 'cris@example.com', 'reader', true)]
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies/c1/invitations': () => json(200, pending),
      'DELETE /companies/c1/invitations/i2': () => { pending = pending.slice(0, 1); return noContent() },
    }))
    renderWithApi(app(), fetch, { route: '/empresas/c1/ajustes/miembros' })

    const table = await screen.findByRole('table', { name: 'Invitaciones pendientes' })
    expect(within(table).getByRole('row', { name: /bea@example.com/ })).toHaveTextContent('Administrador')
    expect(within(table).getByRole('row', { name: /bea@example.com/ })).toHaveTextContent('Olga')
    expect(within(table).getByRole('row', { name: /cris@example.com/ })).toHaveTextContent('Caducada')

    await user.click(within(table).getByRole('button', { name: 'Revocar la invitación de cris@example.com' }))

    expect(callsTo(fetch, 'DELETE /companies/c1/invitations/i2')).toHaveLength(1)
    expect(await screen.findByText('Invitación a cris@example.com revocada: su enlace ya no sirve.'))
      .toBeInTheDocument()
    expect(within(table).queryByText('cris@example.com')).not.toBeInTheDocument()
  })

  it('sin invitaciones pendientes no enseña la tabla', async () => {
    renderWithApi(app(), fakeFetch(routes()), { route: '/empresas/c1/ajustes/miembros' })

    expect(await screen.findByText('No hay invitaciones pendientes.')).toBeInTheDocument()
    expect(screen.queryByRole('table', { name: 'Invitaciones pendientes' })).not.toBeInTheDocument()
  })
})
