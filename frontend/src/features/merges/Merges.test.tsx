/** Clientes y productos repetidos (D118): sugerencias, unir a mano, separar y la ficha. */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { MergedCodes } from './MergedCodes'
import { MergesCard } from './MergesCard'

const URL_ = '/companies/c1/merges'
const side = (code: string, net: string, orders: number, name: string | null = null) => ({
  code, name, sales: [{ currency: 'EUR', net_sales: net, orders }], first_sale: '2026-03-02', last_sale: '2026-03-05',
})
const customers = {
  items: [{ reason: 'same_code', main: side('42', '1234.5000', 7), other: side('0042', '10.0000', 1) }],
  more: false, complete: true,
}
const none = { items: [], more: false, complete: true }
const row = {
  id: 'm1', kind: 'customer', code: 'VIEJO', name: null, main_code: 'NUEVO', main_name: null,
  created_at: '2026-03-02T10:00:00Z', user_name: null,
}

function routes(more: Record<string, (call: Call) => Response> = {}) {
  return {
    [`GET ${URL_}`]: () => json(200, { items: [], next_cursor: null }),
    [`GET ${URL_}/suggestions`]: ({ url }: Call) =>
      json(200, url.searchParams.get('kind') === 'customer' ? customers : none),
    [`POST ${URL_}`]: ({ json: data }: Call) => json(201, { ...row, ...(data as object) }),
    [`POST ${URL_}/dismissals`]: () => new Response(null, { status: 204 }),
    ...more,
  }
}

async function open(fetch: typeof globalThis.fetch) {
  renderWithApi(<MergesCard company={company} />, fetch as ReturnType<typeof fakeFetch>)
  await userEvent.click(screen.getByRole('button', { name: 'Buscar repetidos' }))
}

describe('clientes y productos repetidos', () => {
  it('no busca nada hasta abrirlo, y enseña las ventas de los dos', async () => {
    const fetch = fakeFetch(routes())
    renderWithApi(<MergesCard company={company} />, fetch)
    expect(fetch.calls).toHaveLength(0)

    await userEvent.click(screen.getByRole('button', { name: 'Buscar repetidos' }))

    const pair = await screen.findByRole('group', { name: /El mismo código, escrito de otra forma/ })
    expect(within(pair).getByRole('radio', { name: /^42.*1\.?234,50.*Pedidos: 7.*02\/03\/2026/ })).toBeChecked()
    expect(within(pair).getByRole('radio', { name: /^0042.*10,00.*Pedidos: 1/ })).not.toBeChecked()
    expect(callsTo(fetch, `POST ${URL_}`)).toHaveLength(0)
  })

  it('une con el que se elija de principal', async () => {
    const fetch = fakeFetch(routes())
    await open(fetch)

    await userEvent.click(await screen.findByRole('radio', { name: /^0042/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Unir «42» a «0042»' }))

    expect(await screen.findByText('Hecho: «42» cuenta ahora como «0042».')).toBeInTheDocument()
    expect(callsTo(fetch, `POST ${URL_}`)[0].json).toEqual({ kind: 'customer', code: '42', main_code: '0042' })
    await waitFor(() => expect(callsTo(fetch, `GET ${URL_}/suggestions`)).toHaveLength(2))
  })

  it('lo que no es lo mismo se descarta', async () => {
    const fetch = fakeFetch(routes())
    await open(fetch)

    await userEvent.click(await screen.findByRole('button', { name: '«42» y «0042» no son el mismo' }))

    await waitFor(() => expect(callsTo(fetch, `GET ${URL_}/suggestions`)).toHaveLength(2))
    expect(callsTo(fetch, `POST ${URL_}/dismissals`)[0].json).toEqual({ kind: 'customer', code: '42', other_code: '0042' })
  })

  it('une productos a mano con lo que encuentra el buscador, y enseña el error de la API', async () => {
    const fetch = fakeFetch(routes({
      'GET /companies/c1/search': () => json(200, {
        customers: [], orders: [], products: [{ product_ref: 'P1', product_name: 'Taza', currency: 'EUR' }],
      }),
      [`POST ${URL_}`]: () => json(409, { detail: 'Ese producto ya está unido a otro: sepáralo antes.' }),
    }))
    await open(fetch)
    await userEvent.click(screen.getByRole('button', { name: 'Productos' }))
    expect(await screen.findByText('No hay productos parecidos sin revisar.')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Producto repetido'), 'taz')
    expect(await screen.findByRole('option', { name: 'Taza', hidden: true })).toHaveValue('P1')
    await userEvent.clear(screen.getByLabelText('Producto repetido'))
    await userEvent.type(screen.getByLabelText('Producto repetido'), 'P1')
    await userEvent.type(screen.getByLabelText('Producto con el que te quedas'), 'P2')
    await userEvent.click(screen.getByRole('button', { name: 'Unir' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('ya está unido a otro')
    expect(screen.getByLabelText('Producto repetido')).toHaveValue('P1')
    expect(callsTo(fetch, `POST ${URL_}`)[0].json).toEqual({ kind: 'product', code: 'P1', main_code: 'P2' })
  })

  it('enseña lo unido, con quién y cuándo, y lo separa', async () => {
    const fetch = fakeFetch(routes({
      [`GET ${URL_}`]: () => json(200, { items: [row], next_cursor: null }),
      [`DELETE ${URL_}/m1`]: () => new Response(null, { status: 204 }),
    }))
    await open(fetch)

    const list = await screen.findByRole('list', { name: 'Ya unidos' })
    expect(list).toHaveTextContent('VIEJOCuenta como NUEVO')
    expect(list).toHaveTextContent('Usuario eliminado · 02/03/2026')
    await userEvent.click(within(list).getByRole('button', { name: 'Separar «VIEJO»' }))

    expect(await screen.findByText('Hecho: «VIEJO» vuelve a contar por separado.')).toBeInTheDocument()
    expect(callsTo(fetch, `DELETE ${URL_}/m1`)).toHaveLength(1)
  })

  it('dice si no se ha podido mirar todo', async () => {
    await open(fakeFetch(routes({ [`GET ${URL_}/suggestions`]: () => json(200, { ...none, complete: false }) })))

    expect(await screen.findByText(/no se han podido mirar todos/)).toBeInTheDocument()
  })
})

describe('códigos que reúne una ficha', () => {
  const show = (codes: object[]) => renderWithApi(
    <MergedCodes company={company} kind="product" code="P9" />,
    fakeFetch({ [`GET ${URL_}/group`]: () => json(200, { main_code: 'P1', codes }) }))

  it('los dice todos', async () => {
    show([{ code: 'P9', name: 'Taza' }, { code: 'P8', name: null }])
    expect(await screen.findByText('Reúne las ventas de varios códigos: P1 (el principal), Taza (P9), P8.')).toBeInTheDocument()
  })
})
