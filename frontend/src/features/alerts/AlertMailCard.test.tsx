/** Los avisos por correo (D144). */

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { AlertMailCard } from './AlertMailCard'

const GET = 'GET /companies/c1/alert-subscription'
const PUT = 'PUT /companies/c1/alert-subscription'

it('se piden y se dejan con una casilla', async () => {
  const fetch = fakeFetch({
    [GET]: () => json(200, { available: true, subscribed: false, email: 'olga@example.com' }),
    [PUT]: (call) => json(200, { available: true, email: 'olga@example.com', ...(call.json as object) }),
  })
  renderWithApi(<AlertMailCard company={company} />, fetch)

  const box = await screen.findByRole('checkbox', { name: 'Enviarme los avisos nuevos a olga@example.com' })
  await userEvent.click(box)
  expect(await screen.findByText('Los recibirás a partir de ahora.')).toBeInTheDocument()
  await userEvent.click(box)
  expect(await screen.findByText('Ya no los recibirás.')).toBeInTheDocument()
  expect(callsTo(fetch, PUT).map((c) => c.json)).toEqual([{ subscribed: true }, { subscribed: false }])
})

it('sin correo en la instalación no se ofrece', async () => {
  const fetch = fakeFetch({ [GET]: () => json(200, { available: false, subscribed: false, email: 'olga@example.com' }) })
  renderWithApi(<><AlertMailCard company={company} /><p>fin</p></>, fetch)

  await screen.findByText('fin')
  await expect(screen.findByRole('checkbox', {}, { timeout: 200 })).rejects.toThrow()
})
