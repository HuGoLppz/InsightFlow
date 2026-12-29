/** «Ajustes»: llevarse todos los datos (D96). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../../App'
import type { Company } from '../../api/types'
import { fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'

function open(current: Company, route = '/empresas/c1/ajustes/copia') {
  renderWithApi(<App />, fakeFetch({
    'GET /companies': () => json(200, [current]),
    'GET /auth/me': () => json(200, { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }),
    'GET /companies/c1/profiles': () => json(200, []),
    'GET /companies/c1/api-keys': () => json(200, []),
    'GET /companies/c1/assistant-keys': () => json(200, []),
    'GET /companies/c1/benchmark': () => json(200, { sector: null, sectors: [], month: null, by_currency: [] }),
  }), { route })
}

const link = { name: 'Descargar el ZIP' }

describe('descargar todos los datos', () => {
  it('el propietario tiene el enlace, también al ir a borrar la empresa', async () => {
    open(company)

    expect((await screen.findByRole('link', link)).getAttribute('href')).toMatch(/\/companies\/c1\/data-download$/)
    await userEvent.click(screen.getByRole('button', { name: 'Borrar la empresa…' }))
    expect(within(screen.getByRole('dialog')).getByRole('link', { name: 'descarga todos los datos' }))
      .toBeInTheDocument()
  })

  it('sin el permiso no sale', async () => {
    open({ ...company, permissions: company.permissions.filter((p) => p !== 'download_all') })

    await screen.findByRole('button', { name: 'Borrar la empresa…' })
    expect(screen.queryByRole('link', link)).not.toBeInTheDocument()
  })
})
