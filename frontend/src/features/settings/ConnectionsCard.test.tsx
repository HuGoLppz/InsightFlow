/** Tiendas conectadas (D141). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { ShopConnection } from '../../api/types'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ConnectionsCard } from './ConnectionsCard'

const LIST = 'GET /companies/c1/connections'
const CONNECT = 'POST /companies/c1/connections'
const shop = {
  id: 't1', platform: 'woocommerce', address: 'https://tienda.test', orders_since: '2026-01-01',
  last_ok_at: '2026-06-01T08:00:00Z', problem: null, waiting_batch: null, created_at: '2026-01-01T08:00:00Z',
} as unknown as ShopConnection

const routes = (items: ShopConnection[], available = true) => fakeFetch({
  [LIST]: () => json(200, { available, items }),
  [CONNECT]: () => json(201, shop),
  'POST /companies/c1/connections/t1/fetch': () => json(202, shop),
  'DELETE /companies/c1/connections/t1': () => new Response(null, { status: 204 }),
})

describe('Tienda de internet', () => {
  it('conecta una tienda y no deja el secreto en la pantalla', async () => {
    const fetch = routes([])
    renderWithApi(<ConnectionsCard company={company} />, fetch)

    await userEvent.type(await screen.findByLabelText('Dirección de la tienda'), 'https://tienda.test')
    await userEvent.type(screen.getByLabelText('Clave de cliente'), 'ck_1')
    await userEvent.type(screen.getByLabelText('Secreto'), 'cs_1')
    await userEvent.click(screen.getByRole('button', { name: 'Conectar la tienda' }))

    expect(await screen.findByText(/Tienda conectada/)).toBeInTheDocument()
    expect(callsTo(fetch, CONNECT)[0].json).toMatchObject({
      platform: 'woocommerce', address: 'https://tienda.test', key: 'ck_1', secret: 'cs_1' })
    expect(screen.getByLabelText('Secreto')).toHaveValue('')
    expect(screen.getByLabelText('Secreto')).toHaveAttribute('type', 'password')
  })

  it('dice qué le pasa y lleva a la carga que espera', async () => {
    renderWithApi(<ConnectionsCard company={company} />, routes([{ ...shop, problem: 'credentials', waiting_batch: 'b9' }]))

    const row = await screen.findByRole('listitem', { name: 'https://tienda.test' })
    expect(row).toHaveTextContent('La tienda no acepta la clave.')
    expect(within(row).getByRole('link', { name: 'Revisar la carga' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b9')
  })

  it('trae los pedidos al pedirlo, y pregunta antes de desconectar', async () => {
    const fetch = routes([shop])
    renderWithApi(<ConnectionsCard company={company} />, fetch)

    await userEvent.click(await screen.findByRole('button', { name: 'Traer ahora los pedidos de https://tienda.test' }))
    expect(await screen.findByText(/Apuntado/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Desconectar https://tienda.test' }))
    expect(callsTo(fetch, 'DELETE /companies/c1/connections/t1')).toHaveLength(0)
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Desconectar' }))
    await waitFor(() => expect(callsTo(fetch, 'DELETE /companies/c1/connections/t1')).toHaveLength(1))
  })

  it('sin la clave de la instalación, lo dice y no pide nada', async () => {
    renderWithApi(<ConnectionsCard company={company} />, routes([], false))

    expect(await screen.findByText(/no tiene activadas las conexiones/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Secreto')).not.toBeInTheDocument()
  })
})
