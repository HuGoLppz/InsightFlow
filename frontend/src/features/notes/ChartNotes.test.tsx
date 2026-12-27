/** Las notas debajo de un gráfico de evolución (D104). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { EvolutionChart } from '../panel/EvolutionChart'
import { NotesCompany } from './context'
import '../../test/charts'

const URL_ = '/companies/c1/notes'
const note = {
  id: 'n1', date_from: '2026-03-02', date_to: '2026-03-02', text: 'Obras en la calle',
  author_name: 'Ana', can_edit: true,
}
const points = ['2026-03-01', '2026-03-02'].map((day) => ({ period_start: day, net_sales: '10.00', margin: null }))

function show(fetch: ReturnType<typeof fakeFetch>, permissions = company.permissions) {
  return renderWithApi(
    <NotesCompany.Provider value={{ ...company, permissions }}>
      <EvolutionChart currency="EUR" series={{ points }} period={{ from: '2026-03-01', to: '2026-03-02' }}
                      granularity="day" onGranularity={() => {}} definition={undefined} loading={false} error={null} />
    </NotesCompany.Provider>, fetch)
}

describe('notas de un gráfico', () => {
  it('las lista con su fecha y su marca, y quien no puede escribir solo las lee', async () => {
    const fetch = fakeFetch({ [`GET ${URL_}`]: () => json(200, [{ ...note, can_edit: false }]) })
    show(fetch, ['view'])

    const item = (await screen.findByText('Obras en la calle')).closest('li')!
    expect(item).toHaveTextContent('02/03/2026 · Ana')
    expect(within(item).getByLabelText('Marca 1')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /nota/ })).not.toBeInTheDocument()
    expect(callsTo(fetch, `GET ${URL_}`)[0].url.search).toBe('?date_from=2026-03-01&date_to=2026-03-02')
  })

  it('se añade una nota de un día', async () => {
    const fetch = fakeFetch({
      [`GET ${URL_}`]: () => json(200, []),
      [`POST ${URL_}`]: () => json(201, note),
    })
    show(fetch)

    await userEvent.click(await screen.findByRole('button', { name: 'Añadir nota' }))
    await userEvent.type(screen.getByLabelText('Nota (hasta 150 caracteres)'), 'Campaña')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar la nota' }))

    await waitFor(() => expect(callsTo(fetch, `POST ${URL_}`)[0].json)
      .toEqual({ date_from: '2026-03-02', date_to: '2026-03-02', text: 'Campaña' }))
  })

  it('con muchas, se pliegan', async () => {
    const many = Array.from({ length: 6 }, (_, i) => ({ ...note, id: `n${i}`, text: `Nota ${i}` }))
    show(fakeFetch({ [`GET ${URL_}`]: () => json(200, many) }))

    expect(await screen.findByText('Ver las 6 notas de este periodo')).toBeInTheDocument()
  })
})
