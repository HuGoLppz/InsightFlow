/** El historial de cargas y la página de una carga en inglés y en francés. */

import { screen } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { afterEach, describe, expect, it } from 'vitest'
import { needWords, setLanguage } from '../../i18n'
import { fakeFetch, json } from '../../test/fakeApi'
import { batch, company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { spanishLeft } from '../../test/spanish'
import { BatchHistory } from './BatchHistory'
import { BatchPage } from './BatchPage'

/** Nombres que vienen de los datos, no de la pantalla. */
const DATA = [company.name, 'ventas.csv', 'marzo.csv']

afterEach(async () => { await setLanguage('es') })

async function open(route: string) {
  await needWords('app')
  renderWithApi(
    <Routes>
      <Route path="/empresas/:companyId/datos/cargas" element={<BatchHistory company={company} />} />
      <Route path="/empresas/:companyId/datos/cargas/:batchId" element={<BatchPage company={company} />} />
    </Routes>,
    fakeFetch({
      'GET /companies/c1/imports': () => json(200, {
        items: [batch('confirmed', { id: 'b2', source_filename: 'marzo.csv' }), batch('pending_review')],
        next_cursor: null,
      }),
      'GET /companies/c1/imports/b1': () => json(200, batch('pending_review')),
      'GET /companies/c1/imports/b1/issues': () => json(200, { items: [], next_cursor: null, total: 0 }),
      'GET /companies/c1/imports/b1/overlaps': () => json(200, { lines: 0, batches: [] }),
    }),
    { route })
}

describe.each(['en', 'fr'] as const)('las cargas en %s', (language) => {
  it('el historial no deja textos en español', async () => {
    await setLanguage(language)
    await open('/empresas/c1/datos/cargas')
    await screen.findByRole('link', { name: 'marzo.csv' })

    expect(spanishLeft(document.body, DATA)).toEqual([])
  })

  it('ni la revisión de una carga', async () => {
    await setLanguage(language)
    await open('/empresas/c1/datos/cargas/b1')
    await screen.findByRole('heading', { level: 1 })
    await screen.findAllByRole('button')

    expect(spanishLeft(document.body, DATA)).toEqual([])
  })
})
