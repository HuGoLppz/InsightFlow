/** Los botones para exportar una tabla (D72). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { callsTo, fakeFetch, json } from '../test/fakeApi'
import { company, otherCompany } from '../test/fixtures'
import { renderWithApi } from '../test/render'
import { ExportButtons } from './ExportButtons'

const ROUTE = 'GET /companies/c1/products/export'
const scope = { from: '2026-03-01', to: '2026-03-31', country: 'ES', region: 'label:madrid' }

let saved: { name: string, blob: Blob }[]

beforeEach(() => {
  saved = []
  let last: Blob
  // jsdom no sabe descargar: se apunta qué se habría guardado.
  URL.createObjectURL = vi.fn((blob: Blob) => { last = blob; return 'blob:x' })
  URL.revokeObjectURL = vi.fn()
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push({ name: this.download, blob: last })
  })
})
afterEach(() => vi.restoreAllMocks())

const file = () => new Response('Código;Producto', {
  status: 200,
  headers: { 'Content-Type': 'text/csv', 'Content-Disposition': 'attachment; filename="tienda_productos.csv"' },
})

function open(fetch: ReturnType<typeof fakeFetch>, who = company) {
  renderWithApi(<ExportButtons company={who} table="products" what="productos en EUR" scope={scope}
                               currency="EUR" query={{ order: 'units' }} />, fetch)
}

describe('ExportButtons', () => {
  it('pide el archivo con el filtro puesto y lo guarda con el nombre de la API', async () => {
    const fetch = fakeFetch({ [ROUTE]: file })
    open(fetch)

    const group = screen.getByRole('group', { name: 'Exportar productos en EUR' })
    await userEvent.click(within(group).getByRole('button', { name: 'CSV' }))

    await waitFor(() => expect(saved).toHaveLength(1))
    expect(saved[0].name).toBe('tienda_productos.csv')
    expect(await saved[0].blob.text()).toBe('Código;Producto')
    expect(Object.fromEntries(callsTo(fetch, ROUTE)[0].url.searchParams)).toEqual({
      date_from: '2026-03-01', date_to: '2026-03-31', country: 'ES', region: 'label:madrid',
      currency: 'EUR', format: 'csv', order: 'units',
    })
  })

  it('si falla, lo dice y se puede repetir', async () => {
    open(fakeFetch({ [ROUTE]: () => json(422, { detail: 'hay demasiadas filas' }) }))

    await userEvent.click(screen.getByRole('button', { name: 'Excel' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Hay demasiadas filas')
    expect(saved).toHaveLength(0)
    expect(screen.getByRole('button', { name: 'Excel' })).toBeEnabled()
  })

  it('un lector no ve los botones', () => {
    open(fakeFetch({}), otherCompany)
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })
})
