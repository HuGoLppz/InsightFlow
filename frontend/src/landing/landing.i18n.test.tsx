/** La presentación en inglés y en francés. */

import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it } from 'vitest'
import { needWords, setLanguage } from '../i18n'
import { spanishLeft } from '../test/spanish'
import { LandingPage } from './LandingPage'

afterEach(async () => { await setLanguage('es') })

describe.each(['en', 'fr'] as const)('la presentación en %s', (language) => {
  it('no deja textos en español', async () => {
    await setLanguage(language)
    await needWords('public')
    render(<MemoryRouter><LandingPage contactEmail="hola@insightflow.example" /></MemoryRouter>)

    expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument()
    expect(spanishLeft(document.body, ['hola@insightflow.example', 'Español'])).toEqual([])
  })
})
