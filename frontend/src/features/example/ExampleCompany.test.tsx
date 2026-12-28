/** Mejora 21 (D92): la empresa de ejemplo y los primeros pasos. */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { Root } from '../../Root'
import type { Company } from '../../api/types'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { batch, company, OWNER_PERMISSIONS, otherCompany } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { PanelPage } from '../panel/PanelPage'
import { CompanyPicker } from '../companies/CompanyPicker'

const example: Company = {
  ...company, id: 'ej', name: 'Tienda de ejemplo', is_example: true,
  permissions: OWNER_PERMISSIONS.filter((p) => !['import', 'revert', 'manage_profiles'].includes(p)),
}

const empty = (id: string) => ({
  [`GET /companies/${id}/indicators/coverage`]: () =>
    json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
})

const panel = (of: Company, batches: ReturnType<typeof batch>[] = []) => {
  const fetch = fakeFetch({
    ...empty(of.id),
    [`GET /companies/${of.id}/imports`]: () => json(200, { items: batches, next_cursor: null }),
    'POST /companies/example': () => json(201, example),
    'GET /companies': () => json(200, [of]),
  })
  renderWithApi(<PanelPage company={of} />, fetch)
  return fetch
}

const steps = async () => within(await screen.findByRole('list', { name: 'Primeros pasos' })).getAllByRole('listitem')

describe('primeros pasos en el panel vacío', () => {
  it('sin cargas, el primero está hecho y el segundo invita a importar', async () => {
    panel(company)

    const [create, upload, review] = await steps()
    expect(create).toHaveTextContent(/Crea tu empresa.*Hecho/)
    expect(upload).toHaveTextContent('Importa tu archivo de ventas')
    expect(within(upload).getByRole('link', { name: 'Importar un archivo' }))
      .toHaveAttribute('href', '/empresas/c1/datos/importar')
    expect(review).toHaveTextContent('Revisa la carga y confírmala')
    expect(within(review).queryByRole('link')).not.toBeInTheDocument()
  })

  it('con una carga pendiente, el segundo está hecho y el tercero enlaza a ella', async () => {
    panel(company, [batch('pending_review', { id: 'b7' })])

    const [, upload, review] = await steps()
    expect(upload).toHaveTextContent('Hecho')
    expect(within(review).getByRole('link', { name: 'Revisar la carga' }))
      .toHaveAttribute('href', '/empresas/c1/datos/cargas/b7')
  })

  it('una carga fallida o descartada no cuenta', async () => {
    panel(company, [batch('failed'), batch('discarded', { id: 'b2' })])

    const [, upload] = await steps()
    expect(upload).not.toHaveTextContent('Hecho')
  })

  it('quien no puede importar ve la lista sin botones y a quién pedírselo', async () => {
    panel(otherCompany, [batch('pending_review')])

    const items = await steps()
    expect(items.flatMap((item) => within(item).queryAllByRole('link'))).toEqual([])
    expect(screen.getByText(/pide al propietario o a un administrador de la empresa/)).toBeInTheDocument()
  })

  it('ofrece la empresa de ejemplo', async () => {
    const fetch = panel(company)

    await userEvent.click(await screen.findByRole('button', { name: 'Ver una empresa de ejemplo' }))

    expect(callsTo(fetch, 'POST /companies/example')).toHaveLength(1)
  })
})

describe('elegir empresa', () => {
  it('ofrece la de ejemplo junto a crear la propia y entra en ella', async () => {
    const created: Company[] = []
    const fetch = fakeFetch({ 'POST /companies/example': () => json(201, example) })
    renderWithApi(<CompanyPicker companies={[]} onCreated={(c) => created.push(c)} />, fetch)

    await userEvent.click(screen.getByRole('button', { name: 'Ver una empresa de ejemplo' }))

    await screen.findByRole('button', { name: 'Ver una empresa de ejemplo' })
    expect(created.map((c) => c.id)).toEqual(['ej'])
  })

  it('con la de ejemplo ya creada no la ofrece y la marca en la lista', () => {
    renderWithApi(<CompanyPicker companies={[example]} onCreated={() => {}} />, fakeFetch({}))

    expect(screen.queryByRole('button', { name: 'Ver una empresa de ejemplo' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Tienda de ejemplo/ })).toHaveTextContent('Ejemplo')
  })
})

describe('dentro de la empresa de ejemplo', () => {
  it('avisa de que es inventada y se borra con una confirmación, sin contraseña', async () => {
    let companies = [example]
    const fetch = fakeFetch({
      'GET /auth/me': () => json(200, { id: 'u1', email: 'ana@example.com', display_name: 'Ana', shared: false,
                                        two_factor: false, trial: null }),
      'GET /companies': () => json(200, companies),
      'GET /company-deletions': () => json(200, []),
      ...empty('ej'),
      'GET /companies/ej/imports': () => json(200, { items: [], next_cursor: null }),
      'GET /companies/ej/targets': () => json(200, { currencies: [], months: [] }),
      'GET /companies/ej/origins/values': () => json(200, { dimensions: [] }),
      'DELETE /companies/ej/example': () => {
        companies = []
        return new Response(null, { status: 204 })
      },
    })
    renderWithApi(<Root />, fetch, { route: '/empresas/ej' })

    expect(await screen.findByText(/Los datos de esta empresa son inventados/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Crear mi empresa' })).toBeInTheDocument()
    expect(screen.getAllByText('Ejemplo').length).toBeGreaterThan(0)
    await userEvent.click(screen.getByRole('button', { name: 'Borrar la de ejemplo' }))
    const dialog = screen.getByRole('dialog', { name: '¿Borrar la empresa de ejemplo?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Borrar' }))

    expect(await screen.findByRole('heading', { name: 'Elige una empresa' })).toBeInTheDocument()
    expect(callsTo(fetch, 'DELETE /companies/ej/example')).toHaveLength(1)
  })
})
