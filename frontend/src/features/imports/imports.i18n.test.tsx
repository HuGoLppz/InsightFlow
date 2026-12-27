/** El asistente de importación en inglés y en francés: archivo, perfil y editor. */

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'
import { needWords, setLanguage } from '../../i18n'
import { fakeFetch, json } from '../../test/fakeApi'
import { company, fit, inspection, template } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { spanishLeft } from '../../test/spanish'
import { ImportWizard } from './ImportWizard'

/** Nombres que vienen de los datos: la empresa, el archivo, sus columnas y las plantillas. */
const DATA = [company.name, 'ventas.csv', 'Online Retail (UCI)', /Ejemplo ficticio[^"]*/g]
const COLUMNS = ['Fecha', 'Importe']

afterEach(async () => { await setLanguage('es') })

describe.each(['en', 'fr'] as const)('el asistente de importación en %s', (language) => {
  it('no deja textos en español, ni al elegir el perfil ni al crearlo', async () => {
    await setLanguage(language)
    await needWords('app')
    renderWithApi(<ImportWizard company={company} />, fakeFetch({
      'POST /companies/c1/imports/inspect': () => json(200, inspection({ profiles: [fit('p1', 'Online Retail (UCI)')] })),
      'GET /profile-templates': () => json(200, [template('online_retail', 'Online Retail (UCI)')]),
    }))
    expect(spanishLeft(document.body, [...DATA, ...COLUMNS])).toEqual([])

    await userEvent.upload(document.querySelector('input[type=file]') as HTMLInputElement,
                           new File(['Fecha,Importe\n'], 'ventas.csv', { type: 'text/csv' }))
    await screen.findByRole('radio', { name: /Online Retail \(UCI\)/ })
    expect(spanishLeft(document.body, [...DATA, ...COLUMNS])).toEqual([])

    await userEvent.click(screen.getByRole('button', { name: language === 'en' ? /new profile/i : /nouveau profil/i }))
    expect(spanishLeft(document.body, [...DATA, ...COLUMNS])).toEqual([])
  })
})
