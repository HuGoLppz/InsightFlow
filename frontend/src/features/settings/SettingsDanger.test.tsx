/** Perfiles (D63) y borrar la empresa (D61), en «Ajustes» y «Elige una empresa». */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import App from '../../App'
import type { Company, PendingDeletion, ProfileSummary } from '../../api/types'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company, profileSummary } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

const files = '/empresas/c1/ajustes/archivos'
const copy = '/empresas/c1/ajustes/copia'
type Routes = Record<string, (call: Call) => Response | Promise<Response>>
const PROFILES = 'GET /companies/c1/profiles'
const DELETION = 'POST /companies/c1/deletion'

function routes(current: Company = company, extra: Routes = {}): Routes {
  return {
    'GET /companies': () => json(200, [current]),
    'GET /auth/me': () => json(200, { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }),
    'GET /company-deletions': () => json(200, []),
    [PROFILES]: () => json(200, []),
    'GET /companies/c1/targets': () => json(200, { year: 2026, currencies: [], targets: [], places: [], totals: [] }),
    'GET /companies/c1/api-keys': () => json(200, []),
    'GET /companies/c1/assistant-keys': () => json(200, []),
    'GET /companies/c1/benchmark': () => json(200, { sector: null, sectors: [], month: null, by_currency: [] }),
    ...extra,
  }
}

beforeEach(() => localStorage.clear())

describe('perfiles', () => {
  function withProfiles(initial: ProfileSummary[], extra: Routes = {}) {
    let profiles = initial
    const setArchived = (value: string | null) => () => {
      profiles = profiles.map((p) => (p.id === 'p2' ? { ...p, archived_at: value } : p))
      return json(200, {})
    }
    return fakeFetch(routes(company, {
      [PROFILES]: () => json(200, profiles),
      'DELETE /companies/c1/profiles/p1': () => {
        profiles = profiles.filter((p) => p.id !== 'p1')
        return new Response(null, { status: 204 })
      },
      'POST /companies/c1/profiles/p2/archive': setArchived('2026-12-20T10:00:00Z'),
      'POST /companies/c1/profiles/p2/restore': setArchived(null),
      ...extra,
    }))
  }
  const both = [profileSummary('p1', 'Prueba fallida'), { ...profileSummary('p2', 'TPV'), in_use: true }]

  it('uno sin usar se borra, tras confirmarlo', async () => {
    const fetch = withProfiles(both)
    renderWithApi(<App />, fetch, { route: files })

    await userEvent.click(await screen.findByRole('button', { name: 'Borrar el perfil Prueba fallida' }))
    const dialog = screen.getByRole('dialog', { name: '¿Borrar el perfil «Prueba fallida»?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Borrar el perfil' }))

    expect(await screen.findByText('Perfil «Prueba fallida» borrado.')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('listitem', { name: 'Prueba fallida' })).not.toBeInTheDocument())
    expect(callsTo(fetch, PROFILES)[0].url.searchParams.get('include_archived')).toBe('true')
  })

  it('uno usado se archiva y se recupera', async () => {
    renderWithApi(<App />, withProfiles(both), { route: files })

    await userEvent.click(await screen.findByRole('button', { name: 'Archivar el perfil TPV' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Recuperar el perfil TPV' }))
    expect(await screen.findByRole('button', { name: 'Archivar el perfil TPV' })).toBeInTheDocument()
  })

  it('si no se puede, enseña el motivo', async () => {
    renderWithApi(<App />, withProfiles(both, {
      'POST /companies/c1/profiles/p2/archive': () => json(409, { detail: 'No se puede archivar.' }),
    }), { route: files })
    await userEvent.click(await screen.findByRole('button', { name: 'Archivar el perfil TPV' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No se puede archivar.')
  })
})

describe('borrar la empresa', () => {
  const pending: PendingDeletion = {
    company_id: 'c1', name: company.name, timezone: 'Europe/Madrid', delete_after: '2026-12-29T10:00:00Z',
  }

  it('pide el nombre exacto y la contraseña, y se puede recuperar', async () => {
    let deleted = false
    const fetch = fakeFetch(routes(company, {
      'GET /companies': () => json(200, deleted ? [] : [company]),
      'GET /company-deletions': () => json(200, deleted ? [pending] : []),
      [DELETION]: () => { deleted = true; return json(202, pending) },
      'DELETE /company-deletions/c1': () => { deleted = false; return new Response(null, { status: 204 }) },
    }))
    renderWithApi(<App />, fetch, { route: copy })

    await userEvent.click(await screen.findByRole('button', { name: 'Borrar la empresa…' }))
    const dialog = screen.getByRole('dialog')
    const confirm = within(dialog).getByRole('button', { name: 'Borrar la empresa' })
    await userEvent.type(within(dialog).getByLabelText('Tu contraseña'), 'secreta')
    await userEvent.type(within(dialog).getByLabelText(/Escribe «Empresa de demostración»/), 'Empresa')
    expect(confirm).toBeDisabled()
    await userEvent.type(within(dialog).getByLabelText(/Escribe/), ' de demostración')
    await userEvent.click(confirm)

    const list = await screen.findByRole('region', { name: 'Empresas que se van a borrar' })
    expect(callsTo(fetch, DELETION)[0].json).toEqual({ password: 'secreta', name: company.name })
    expect(list).toHaveTextContent(/Se borrará el 29.*2026/)
    expect(screen.queryByRole('link', { name: /Empresa de demostración/ })).not.toBeInTheDocument()

    await userEvent.click(within(list).getByRole('button', { name: `Recuperar ${company.name}` }))
    expect(await screen.findByRole('link', { name: /Empresa de demostración/ })).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Empresas que se van a borrar' })).not.toBeInTheDocument()
  })

  it('con la contraseña mal, lo dice y no borra nada', async () => {
    renderWithApi(<App />, fakeFetch(routes(company, {
      [DELETION]: () => json(400, { detail: 'La contraseña no es correcta.' }),
    })), { route: copy })
    await userEvent.click(await screen.findByRole('button', { name: 'Borrar la empresa…' }))
    const dialog = screen.getByRole('dialog')
    await userEvent.type(within(dialog).getByLabelText(/Escribe/), company.name)
    await userEvent.type(within(dialog).getByLabelText('Tu contraseña'), 'mal')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Borrar la empresa' }))
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('La contraseña no es correcta.')
  })

  it('un administrador no lo ve', async () => {
    const admin: Company = { ...company, role: 'admin',
                             permissions: ['export', 'import', 'manage_company', 'manage_profiles', 'view'] }
    renderWithApi(<App />, fakeFetch(routes(admin)), { route: copy })
    expect(await screen.findByText(/Tu rol \(Administrador\) no permite cambiar estos ajustes/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Borrar la empresa…' })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Copia y borrado' })).not.toBeInTheDocument()
  })
})
