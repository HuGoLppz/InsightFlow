/** «Ajustes»: las claves para subir archivos desde otro programa (D93). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../../App'
import type { ApiKey } from '../../api/types'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company, profileSummary } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

const key: ApiKey = {
  id: 'k1', name: 'Caja', kind: 'sales', profile_id: 'p1', profile_name: 'TPV', created_by_name: 'Olga',
  created_at: '2026-12-20T10:00:00+00:00', last_used_at: null, revoked_at: null, status: 'active',
}

function routes(keys: ApiKey[] = [key]) {
  return {
    'GET /companies': () => json(200, [company]),
    'GET /auth/me': () => json(200, { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }),
    'GET /companies/c1/profiles': () => json(200, [profileSummary('p1', 'TPV')]),
    'GET /companies/c1/api-keys': () => json(200, keys),
    'GET /companies/c1/assistant-keys': () => json(200, []),
    'GET /companies/c1/benchmark': () => json(200, { sector: null, sectors: [], month: null, by_currency: [] }),
    'POST /companies/c1/api-keys': () => json(201, { ...key, id: 'k2', name: 'Nueva', key: 'ifk_secreta' }),
    'DELETE /companies/c1/api-keys/k1': () => new Response(null, { status: 204 }),
  }
}

const open = (fetch: ReturnType<typeof fakeFetch>) => renderWithApi(<App />, fetch, { route: '/empresas/c1/ajustes/conexiones' })

describe('claves de subida', () => {
  it('crea una clave y la enseña una vez, con la dirección de subida', async () => {
    const fetch = fakeFetch(routes([]))
    open(fetch)

    await userEvent.type(await screen.findByLabelText('Nombre de la clave'), 'Nueva')
    await screen.findByRole('option', { name: 'TPV' })
    await userEvent.click(screen.getByRole('button', { name: 'Crear la clave' }))

    expect(await screen.findByLabelText('Clave nueva')).toHaveValue('ifk_secreta')
    expect((screen.getByLabelText('Dirección de subida') as HTMLInputElement).value).toMatch(/\/companies\/c1\/imports$/)
    expect(callsTo(fetch, 'POST /companies/c1/api-keys')[0].json)
      .toEqual({ name: 'Nueva', kind: 'sales', profile_id: 'p1' })
  })

  it('revoca después de confirmarlo', async () => {
    const fetch = fakeFetch(routes())
    open(fetch)

    const item = await screen.findByRole('listitem', { name: 'Caja' })
    await userEvent.click(within(item).getByRole('button', { name: 'Revocar «Caja»' }))
    await userEvent.click(screen.getByRole('button', { name: 'Revocar la clave' }))

    expect(callsTo(fetch, 'DELETE /companies/c1/api-keys/k1')).toHaveLength(1)
  })
})
