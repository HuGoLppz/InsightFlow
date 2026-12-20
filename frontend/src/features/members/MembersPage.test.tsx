/** Gestión de miembros, tarea 3: la pantalla «Miembros» (D45 y D46). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App, { SELECTED_COMPANY_KEY } from '../../App'
import type { Member } from '../../api/types'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company, otherCompany } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

const me = { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }

function member(id: string, display_name: string, role: Member['role']): Member {
  return { user_id: id, email: `${display_name.toLowerCase()}@example.com`, display_name, role,
           joined_at: '2026-12-01T10:00:00Z' }
}

const olga = member('u1', 'Olga', 'owner')
const ana = member('u2', 'Ana', 'analyst')
const noContent = () => new Response(null, { status: 204 })

function routes(members: Member[] = [olga, ana], extra: Record<string, (call: Call) => Response> = {},
                companies = [company]) {
  return {
    'GET /companies': () => json(200, companies),
    'GET /auth/me': () => json(200, me),
    'GET /companies/c1/members': () => json(200, members),
    ...extra,
  }
}

const sidebar = () => screen.getByRole('navigation', { name: 'Secciones' })
const row = async (name: RegExp) =>
  within(await screen.findByRole('table', { name: 'Miembros' })).getByRole('row', { name })

describe('pantalla «Miembros» del propietario', () => {
  it('lista los miembros con su rol; la fila propia se marca y no se puede quitar', async () => {
    renderWithApi(<App />, fakeFetch(routes()), { route: '/empresas/c1/miembros' })

    expect(await screen.findByRole('heading', { level: 1, name: 'Miembros' })).toBeInTheDocument()
    const anaRow = await row(/Ana/)
    expect(anaRow).toHaveTextContent('ana@example.com')
    expect(within(anaRow).getByRole('combobox', { name: 'Rol de Ana' })).toHaveValue('analyst')
    expect(within(anaRow).getByRole('button', { name: 'Quitar a Ana' })).toBeInTheDocument()

    const ownRow = await row(/Olga/)
    expect(ownRow).toHaveTextContent('(tú)')
    expect(within(ownRow).queryByRole('button', { name: /Quitar/ })).not.toBeInTheDocument()
    expect(within(sidebar()).getByRole('link', { name: 'Miembros' })).toHaveAttribute('aria-current', 'page')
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
    renderWithApi(<App />, fetch, { route: '/empresas/c1/miembros' })

    await userEvent.selectOptions(within(await row(/Ana/)).getByRole('combobox', { name: 'Rol de Ana' }), 'admin')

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
    renderWithApi(<App />, fetch, { route: '/empresas/c1/miembros' })

    const select = within(await row(/Olga/)).getByRole('combobox', { name: 'Rol de Olga' })
    await userEvent.selectOptions(select, 'reader')

    expect(await screen.findByRole('alert')).toHaveTextContent('La empresa se quedaría sin propietario')
    expect(select).toHaveValue('owner')
  })

  it('al cambiarse su propio rol, vuelve a pedir sus empresas', async () => {
    const fetch = fakeFetch(routes([olga, member('u3', 'Bea', 'owner')], {
      'PATCH /companies/c1/members/u1': () => json(200, { ...olga, role: 'admin' }),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/miembros' })

    await userEvent.selectOptions(within(await row(/Olga/)).getByRole('combobox', { name: 'Rol de Olga' }), 'admin')

    await screen.findByText('Olga ahora es Administrador.')
    expect(callsTo(fetch, 'GET /companies').length).toBe(2)
  })

  it('quita a un miembro tras confirmarlo en una ventana', async () => {
    let members = [olga, ana]
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies/c1/members': () => json(200, members),
      'DELETE /companies/c1/members/u2': () => { members = [olga]; return noContent() },
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/miembros' })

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

describe('salir de la empresa', () => {
  it('quien no es propietario no ve la lista, pero puede salir', async () => {
    const reader = { ...otherCompany, id: 'c1' }
    let companies = [reader]
    const fetch = fakeFetch(routes(undefined, {
      'GET /companies': () => json(200, companies),
      'DELETE /companies/c1/membership': () => { companies = []; return noContent() },
    }, [reader]))
    localStorage.setItem(SELECTED_COMPANY_KEY, 'c1')
    renderWithApi(<App />, fetch, { route: '/empresas/c1/miembros' })

    expect(await screen.findByText(/Solo el propietario de la empresa ve y gestiona sus miembros/))
      .toHaveTextContent('Tu rol es Lector')
    expect(screen.queryByRole('table', { name: 'Miembros' })).not.toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/members')).toHaveLength(0)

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
    renderWithApi(<App />, fetch, { route: '/empresas/c1/miembros' })

    await userEvent.click(await screen.findByRole('button', { name: 'Salir de la empresa' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Salir de la empresa' }))

    expect(await within(screen.getByRole('dialog')).findByRole('alert'))
      .toHaveTextContent('La empresa se quedaría sin propietario')
  })

  it('todos los roles ven «Miembros» en el menú', async () => {
    const reader = { ...otherCompany, id: 'c1' }
    renderWithApi(<App />, fakeFetch(routes(undefined, {}, [reader])), { route: '/empresas/c1/miembros' })

    // La lista solo la ve el propietario; salir de la empresa, todos.
    expect(await within(await screen.findByRole('navigation', { name: 'Secciones' }))
      .findByRole('link', { name: 'Miembros' })).toHaveAttribute('href', '/empresas/c1/miembros')
  })
})
