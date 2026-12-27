/** La ayuda en inglés y en francés: sus artículos, su índice y su buscador. */

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { needWords, setLanguage } from '../../i18n'
import { fakeFetch } from '../../test/fakeApi'
import { renderWithApi } from '../../test/render'
import { spanishLeft } from '../../test/spanish'
import { helpGroups } from './content'
import { HelpPage } from './HelpPage'

const EMAIL = 'soporte@insightflow.example'

afterEach(async () => { await setLanguage('es') })

describe.each([['en', 'password'], ['fr', 'mot de passe']] as const)('la ayuda en %s', (language, word) => {
  it('no deja textos en español, ni en los artículos ni al buscar', async () => {
    await setLanguage(language)
    await needWords('public')
    renderWithApi(<HelpPage contactEmail={EMAIL} />, fakeFetch({}))

    expect(spanishLeft(document.body, [EMAIL])).toEqual([])
    for (const group of helpGroups) expect(screen.getAllByText(group.title).length).toBeGreaterThan(0)

    await userEvent.type(screen.getByRole('searchbox'), word)
    expect(document.querySelectorAll('details').length).toBeGreaterThan(0)
    expect(spanishLeft(document.body, [EMAIL])).toEqual([])
  })
})
