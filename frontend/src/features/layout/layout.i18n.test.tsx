/** La navegación en inglés y en francés, en ordenador y en móvil (con «Más» abierto). */

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { needWords, setLanguage } from '../../i18n'
import { fakeFetch, json } from '../../test/fakeApi'
import { company, otherCompany } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { setScreen } from '../../test/screen'
import { spanishLeft } from '../../test/spanish'
import { CompanyLayout } from './CompanyLayout'
import { Route, Routes } from 'react-router'

/** Nombres que vienen de los datos, no de la pantalla. */
const DATA = [company.name, otherCompany.name]

afterEach(async () => { await setLanguage('es') })

async function open(language: 'en' | 'fr') {
  await setLanguage(language)
  await needWords('app')
  renderWithApi(
    <Routes>
      <Route path="/empresas/:companyId/*" element={<CompanyLayout companies={[company, otherCompany]} />} />
    </Routes>,
    fakeFetch({
      'GET /auth/me': () => json(200, { id: 'u1', email: 'ana@example.com', display_name: 'Ana', shared: false }),
    }),
    { route: '/empresas/c1/datos/cargas' })
}

describe.each(['en', 'fr'] as const)('la navegación en %s', (language) => {
  it('no deja textos en español en la barra lateral', async () => {
    await open(language)
    expect(screen.getAllByRole('navigation').length).toBeGreaterThan(0)
    expect(spanishLeft(document.body, DATA)).toEqual([])
  })

  it('ni en la barra inferior y «Más» del móvil', async () => {
    setScreen('phone')
    await open(language)
    await userEvent.click(screen.getByRole('button', { name: language === 'en' ? 'More' : 'Plus' }))
    expect(spanishLeft(document.body, DATA)).toEqual([])
  })
})
