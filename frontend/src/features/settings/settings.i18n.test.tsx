/** Las tarjetas de «Ajustes» en inglés y en francés. */

import { screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { needWords, setLanguage } from '../../i18n'
import { fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { spanishLeft } from '../../test/spanish'
import { ActivityCard } from './ActivityCard'
import { ApiKeysCard } from './ApiKeysCard'
import { AssistantKeysCard } from './AssistantKeysCard'
import { DeleteCompanyCard } from './DeleteCompanyCard'
import { DownloadDataCard } from './DownloadDataCard'
import { ProfilesCard } from './ProfilesCard'

afterEach(async () => { await setLanguage('es') })

describe.each(['en', 'fr'] as const)('«Ajustes» en %s', (language) => {
  it('sus tarjetas no dejan textos en español', async () => {
    await setLanguage(language)
    await needWords('app')
    renderWithApi(<>
      <ProfilesCard company={company} />
      <ApiKeysCard company={company} />
      <AssistantKeysCard company={company} />
      <ActivityCard company={company} />
      <DownloadDataCard company={company} />
      <DeleteCompanyCard company={company} />
    </>, fakeFetch({
      'GET /companies/c1/profiles': () => json(200, []),
      'GET /companies/c1/api-keys': () => json(200, []),
      'GET /companies/c1/assistant-keys': () => json(200, []),
      'GET /companies/c1/activity': () => json(200, { items: [], next_cursor: null }),
    }))
    await screen.findAllByRole('button')

    expect(spanishLeft(document.body, [company.name])).toEqual([])
  })
})
