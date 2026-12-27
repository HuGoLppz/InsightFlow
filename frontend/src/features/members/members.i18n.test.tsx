/** «Miembros» en inglés y en francés. */

import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { needWords, setLanguage } from '../../i18n'
import { fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { spanishLeft } from '../../test/spanish'
import { MembersPage } from './MembersPage'

const olga = { user_id: 'u1', email: 'olga@example.com', display_name: 'Olga', role: 'owner', joined_at: '2026-12-01T10:00:00Z' }
const ana = { ...olga, user_id: 'u2', email: 'ana@example.com', display_name: 'Ana', role: 'analyst' }

afterEach(async () => { await setLanguage('es') })

describe.each(['en', 'fr'] as const)('«Miembros» en %s', (language) => {
  it('no deja textos en español', async () => {
    await setLanguage(language)
    await needWords('app')
    renderWithApi(<MembersPage company={company} />, fakeFetch({
      'GET /auth/me': () => json(200, { id: 'u1', email: olga.email, display_name: 'Olga' }),
      'GET /companies/c1/members': () => json(200, [olga, ana]),
      'GET /companies/c1/invitations': () => json(200, []),
    }))
    await screen.findAllByText('ana@example.com')

    expect(spanishLeft(document.body, [company.name])).toEqual([])
  })
})
