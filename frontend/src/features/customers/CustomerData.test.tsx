/** Nombres de clientes (D142) y borrar los datos de uno (D146). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { CustomerName, useCustomerNames } from './CustomerNames'
import { EraseCustomer } from './EraseCustomer'

const NAMES = 'POST /companies/c1/customer-names'
const ERASE = 'POST /companies/c1/customer-erasure'

function List({ codes }: { codes: string[] }) {
  const names = useCustomerNames(company, codes)
  return <ul>{codes.map((code) => <li key={code}>{code} <CustomerName names={names} code={code} /></li>)}</ul>
}

it('enseña el nombre junto al código, y solo el código si no lo hay o es lo mismo', async () => {
  const fetch = fakeFetch({ [NAMES]: () => json(200, { names: { 'M-1': 'Ana Ruiz', eva: 'Eva' } }) })
  renderWithApi(<List codes={['M-1', 'eva', 'M-2']} />, fetch)

  expect(await screen.findByText('Ana Ruiz')).toBeInTheDocument()
  expect(screen.getAllByRole('listitem').map((li) => li.textContent?.trim())).toEqual(['M-1 Ana Ruiz', 'eva', 'M-2'])
  // En el cuerpo y no en la dirección: los códigos pueden ser correos.
  expect(callsTo(fetch, NAMES)[0].url.search).toBe('')
})

it('si los nombres fallan, quedan los códigos', async () => {
  renderWithApi(<List codes={['M-1']} />, fakeFetch({ [NAMES]: () => json(500, {}) }))

  expect(await screen.findByText('M-1')).toBeInTheDocument()
})

it('borra los datos de un cliente solo después de confirmarlo', async () => {
  const fetch = fakeFetch({ [ERASE]: () => json(200, { lines: 3, files: 1 }) })
  renderWithApi(<EraseCustomer company={company} customer="ana@example.com" />, fetch)

  await userEvent.click(screen.getByText('Borrar los datos de este cliente'))
  await userEvent.click(screen.getByRole('button', { name: 'Borrar sus datos' }))
  const dialog = screen.getByRole('dialog', { name: '¿Borrar los datos de «ana@example.com»?' })
  expect(dialog).toHaveTextContent('No se puede deshacer.')
  expect(callsTo(fetch, ERASE)).toHaveLength(0)
  await userEvent.click(within(dialog).getByRole('button', { name: 'Borrar sus datos' }))
  await waitFor(() => expect(callsTo(fetch, ERASE)[0].json).toEqual({ customer: 'ana@example.com' }))
})
