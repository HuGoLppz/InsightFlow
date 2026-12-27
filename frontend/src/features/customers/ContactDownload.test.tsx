/** Los correos para Mailchimp o Klaviyo (D107): quién los ve, qué se cuenta y qué se pide. */

import { fireEvent, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ContactList } from '../../api/client'
import type { Company } from '../../api/types'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ContactDownload } from './ContactDownload'

const COUNT = 'GET /companies/c1/segments/contacts'
const EXPORT = 'GET /companies/c1/segments/contacts/export'
const SEGMENT: ContactList = {
  kind: 'segment', scope: { from: '2026-01-01', to: '2026-12-31', store: 'label:centro' }, currency: 'EUR', segment: 2,
}
const file = () => new Response('Email\r\n', {
  headers: { 'Content-Disposition': 'attachment; filename="tienda_correos_klaviyo_segmento-2.csv"' },
})

function show(counts: object, { who = company, list = SEGMENT, routes = {} }:
  { who?: Company, list?: ContactList, routes?: Record<string, (call: Call) => Response> } = {}) {
  const fetch = fakeFetch({ [COUNT]: () => json(200, counts), [EXPORT]: file, ...routes })
  renderWithApi(<ContactDownload company={who} list={list} title="Correos del segmento 2" />, fetch)
  return fetch
}

/** jsdom no abre un `details` al pulsarlo. */
function open() {
  const details = screen.getByText('Correos del segmento 2').closest('details')!
  details.open = true
  fireEvent(details, new Event('toggle'))
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:x')
  URL.revokeObjectURL = vi.fn()
  HTMLAnchorElement.prototype.click = vi.fn()
})

describe('descargar los correos', () => {
  it('no cuenta nada hasta abrirlo; dice cuántos faltan y recuerda el consentimiento', async () => {
    const fetch = show({ customers: 12, with_email: 9, without_email: 3, addresses: 8 })
    expect(fetch.calls).toHaveLength(0)

    open()

    expect((await screen.findByText(/Clientes sin correo/)).parentElement).toHaveTextContent('3')
    expect(screen.getByText(/comparten correo/)).toHaveTextContent('8')
    expect(screen.getByText(/necesitas su consentimiento/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Descargar para Klaviyo' }))
    const asked = callsTo(fetch, EXPORT)[0].url.searchParams
    expect(Object.fromEntries(asked)).toEqual({
      date_from: '2026-01-01', date_to: '2026-12-31', store: 'label:centro', currency: 'EUR', segment: '2', format: 'klaviyo' })
    expect(HTMLAnchorElement.prototype.click).toHaveBeenCalledOnce()
  })

  it('sin ningún correo explica cómo tenerlos y no ofrece el archivo', async () => {
    show({ customers: 12, with_email: 0, without_email: 12, addresses: 0 })
    open()

    expect(await screen.findByText(/Ningún cliente de esta lista tiene correo/)).toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('de los que se están perdiendo no manda fechas', async () => {
    const fetch = show({}, {
      list: { kind: 'lapsing', place: { country: 'ES' }, currency: 'EUR' },
      routes: { 'GET /companies/c1/customers/lapsing/contacts': () =>
        json(200, { customers: 0, with_email: 0, without_email: 0, addresses: 0 }) },
    })
    open()

    expect(await screen.findByText('No hay clientes en esta lista.')).toBeInTheDocument()
    expect(Object.fromEntries(fetch.calls[0].url.searchParams)).toEqual({ country: 'ES', currency: 'EUR' })
  })

  it('quien no puede descargarlos no ve nada', () => {
    show({}, { who: { ...company, role: 'analyst', permissions: ['export', 'view'] } })

    expect(screen.queryByText('Correos del segmento 2')).not.toBeInTheDocument()
  })
})
