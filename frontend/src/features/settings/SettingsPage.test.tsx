/** Pantalla «Ajustes»: el nombre y la zona horaria de la empresa (D53). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../../App'
import type { Company } from '../../api/types'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company, importingAnalyst } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { openAccount, pagesOf, sections, support } from '../../test/navigation'

/** Una API que guarda los cambios de la empresa, como la de verdad. */
function routes(initial: Company = company, extra: Record<string, (call: Call) => Response | Promise<Response>> = {}) {
  let current = initial
  return {
    'GET /companies': () => json(200, [current]),
    'GET /auth/me': () => json(200, { id: 'u1', email: 'olga@example.com', display_name: 'Olga' }),
    'GET /companies/c1/profiles': () => json(200, []),
    // La tarjeta de los objetivos (D89), que tiene sus propios tests.
    'GET /companies/c1/targets': () => json(200, { year: 2026, currencies: [], targets: [], places: [], totals: [] }),
    'GET /companies/c1/api-keys': () => json(200, []),
    'GET /companies/c1/assistant-keys': () => json(200, []),
    'GET /companies/c1/benchmark': () => json(200, { sector: null, sectors: [], month: null, by_currency: [] }),
    'PATCH /companies/c1': (call: Call) => {
      current = { ...current, ...(call.json as Partial<Company>) }
      return json(200, current)
    },
    ...extra,
  }
}

const PATCH = 'PATCH /companies/c1'
const route = '/empresas/c1/ajustes'
const nameField = () => screen.findByLabelText('Nombre')
const zoneField = () => screen.getByLabelText('Zona horaria')
const save = () => screen.getByRole('button', { name: 'Guardar los cambios' })

describe('pantalla «Ajustes»', () => {
  it('enseña los datos de la empresa y no deja guardar sin cambios', async () => {
    renderWithApi(<App />, fakeFetch(routes()), { route })

    expect(await nameField()).toHaveValue('Empresa de demostración')
    expect(zoneField()).toHaveValue('Europe/Madrid')
    expect(save()).toBeDisabled()
    expect(within(await support()).getByRole('link', { name: 'Ajustes' })).toHaveAttribute('aria-current', 'page')
  })

  it('cada apartado tiene su pantalla, y se llega desde la segunda fila', async () => {
    renderWithApi(<App />, fakeFetch(routes()), { route })

    await nameField()
    expect(within(await pagesOf('Ajustes')).getAllByRole('link').map((link) => link.textContent))
      .toEqual(['Empresa', 'Objetivos', 'Archivos', 'Conexiones', 'Miembros', 'Copia y borrado'])
    const pages = [['Objetivos', 'Objetivos de ventas'], ['Archivos', 'Perfiles de importación'],
      ['Conexiones', 'Subida automática'], ['Copia y borrado', 'Borrar la empresa']]
    for (const [name, card] of pages) {
      await userEvent.click(within(await pagesOf('Ajustes')).getByRole('link', { name }))
      expect(await screen.findByRole('heading', { level: 1, name })).toBeInTheDocument()
      expect(await screen.findByRole('heading', { level: 2, name: card })).toBeInTheDocument()
    }
  })

  it.each([
    ['#targets-title', 'Objetivos'], ['#profiles-title', 'Archivos'], ['#api-keys-title', 'Conexiones'], ['#delete-company', 'Copia y borrado'],
  ])('un enlace antiguo a %s abre «%s»', async (hash, title) => {
    renderWithApi(<App />, fakeFetch(routes()), { route: `${route}${hash}` })
    expect(await screen.findByRole('heading', { level: 1, name: title })).toBeInTheDocument()
  })

  it('cambia el nombre, enviando solo eso, y se ve al momento en la cabecera', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<App />, fetch, { route })

    await userEvent.clear(await nameField())
    await userEvent.type(await nameField(), 'Tienda nueva')
    await userEvent.click(save())

    expect(await screen.findByRole('status')).toHaveTextContent('Cambios guardados.')
    expect(callsTo(fetch, PATCH)[0].json).toEqual({ name: 'Tienda nueva' })
    expect(screen.getByRole('button', { name: 'Tienda nueva' })).toBeInTheDocument()
    expect(save()).toBeDisabled()
  })

  it('cambia el día en que empieza la semana y el mes en que empieza el año (D114)', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<App />, fetch, { route })

    await nameField()
    await userEvent.selectOptions(screen.getByLabelText('La semana empieza en'), 'Domingo')
    await userEvent.selectOptions(screen.getByLabelText('El año empieza en'), 'Abril')
    await userEvent.click(save())

    expect(await screen.findByRole('status')).toHaveTextContent('Cambios guardados.')
    expect(callsTo(fetch, PATCH)[0].json).toEqual({ week_start: 6, year_start_month: 4 })
    expect(save()).toBeDisabled()
  })

  it('cambia la zona horaria, y sus análisis se vuelven a pedir sin enseñar los de antes', async () => {
    // La segunda vez no responde: así se ve si queda algo guardado de la primera.
    let asked = 0
    const fetch = fakeFetch(routes(company, {
      'GET /companies/c1/indicators/coverage': () => (++asked > 1
        ? new Promise<Response>(() => {})
        : json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null })),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/clientes' })
    await screen.findByRole('heading', { name: 'Aún no hay ventas confirmadas' })

    await userEvent.click(within(await support()).getByRole('link', { name: 'Ajustes' }))
    await userEvent.clear(zoneField())
    await userEvent.type(zoneField(), 'Atlantic/Canary')
    await userEvent.click(save())
    await screen.findByText('Cambios guardados.')
    expect(callsTo(fetch, PATCH)[0].json).toEqual({ timezone: 'Atlantic/Canary' })
    expect(within(await openAccount()).getByText('Propietario · Atlantic/Canary')).toBeInTheDocument()

    await userEvent.click(within(await sections()).getByRole('link', { name: 'Clientes' }))
    expect(await screen.findByText('Cargando…')).toBeInTheDocument()
    expect(asked).toBe(2)
  })

  it('si la API rechaza la zona, lo explica y conserva lo escrito', async () => {
    renderWithApi(<App />, fakeFetch(routes(company, {
      [PATCH]: () => json(422, { detail: [{ loc: ['body', 'timezone'], type: 'value_error',
        msg: 'Zona horaria desconocida: Marte. Elige una de la lista, como Europe/Madrid.' }] }),
    })), { route })

    await nameField()
    await userEvent.clear(zoneField())
    await userEvent.type(zoneField(), 'Marte')
    await userEvent.click(save())

    expect(await screen.findByRole('alert')).toHaveTextContent('Zona horaria desconocida: Marte')
    expect(zoneField()).toHaveValue('Marte')
  })

  it('un administrador también puede', async () => {
    const admin: Company = { ...company, role: 'admin', permissions: ['import', 'manage_company', 'view'] }
    renderWithApi(<App />, fakeFetch(routes(admin)), { route })

    expect(await nameField()).toBeInTheDocument()
  })

  it('quien no puede cambiarlos no ve el enlace, y la dirección se lo explica', async () => {
    renderWithApi(<App />, fakeFetch(routes(importingAnalyst)), { route })

    expect(await screen.findByText(/Tu rol \(Analista\) no permite cambiar los datos de la empresa/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Nombre')).not.toBeInTheDocument()
    // «Ajustes» le lleva a los miembros, que es lo que sí puede ver.
    expect(within(await support()).getByRole('link', { name: 'Ajustes' })).toHaveAttribute('href', '/empresas/c1/ajustes/miembros')
    expect(screen.queryByRole('link', { name: 'Empresa' })).not.toBeInTheDocument()
  })
})
