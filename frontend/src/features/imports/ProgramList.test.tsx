/**
 * «¿De qué programa viene?» (mejora 20, D97): las plantillas, cómo sacar su archivo,
 * qué no habrá y lo que se pregunta antes de crear el perfil.
 */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company, inspection, profile } from '../../test/fixtures'
import type { Inspection, ProfileTemplate } from '../../api/types'
import { renderWithApi } from '../../test/render'
import { ImportWizard } from './ImportWizard'

const INSPECT = 'POST /companies/c1/imports/inspect'
const definition = {
  name: 'PrestaShop: lista de pedidos', columns: { amount: 'Total' }, currency: 'EUR',
  default_tax_rate: '21', status_values: { Shipped: 'completed' },
}
const templates = [
  {
    key: 'prestashop', definition,
    guide: { steps: ['Entra en «Pedidos».', 'Exporta la lista.'], missing: ['Análisis de productos'], untested: true },
  },
  {
    key: 'shopify', definition: { name: 'Shopify: pedidos', columns: {} },
    guide: { steps: ['Pulsa «Exportar».'], missing: ['Márgenes'], untested: true },
  },
] as unknown as ProfileTemplate[]

const found = [
  {
    key: 'prestashop', fits: true, missing_columns: [], definition,
    questions: {
      currency: true, tax_rate: true, decimal_separator: false,
      date_formats: ['%d/%m/%Y', '%m/%d/%Y'], statuses: ['Frozen'],
    },
  },
  {
    key: 'shopify', fits: false, missing_columns: ['Lineitem price'],
    definition: templates[1].definition,
    questions: { currency: false, tax_rate: false, decimal_separator: false, date_formats: [], statuses: [] },
  },
] as unknown as Inspection['templates']

async function open(extra: Parameters<typeof fakeFetch>[0] = {}) {
  const fetch = fakeFetch({
    [INSPECT]: () => json(200, inspection({ templates: found })),
    'GET /profile-templates': () => json(200, templates),
    ...extra,
  })
  renderWithApi(<ImportWizard company={company} />, fetch)
  await userEvent.upload(await screen.findByLabelText('Elegir un archivo CSV o Excel'),
                         new File(['x'], 'pedidos.csv', { type: 'text/csv' }))
  const region = await screen.findByRole('region', { name: '¿De qué programa viene?' })
  await within(region).findByRole('radio', { name: /PrestaShop: lista de pedidos/ })
  return { fetch, region }
}

describe('¿De qué programa viene?', () => {
  it('propone la que encaja, con sus pasos, lo que no habrá y que no está probada', async () => {
    const { region } = await open()

    const mine = within(region).getByRole('radio', { name: /PrestaShop: lista de pedidos/ })
    expect(mine).toBeChecked()
    expect(mine.closest('label')).toHaveTextContent('Sus columnas coinciden')
    const form = within(region).getByRole('form', { name: 'PrestaShop: lista de pedidos' })
    expect(form).toHaveTextContent('sin haberlo probado con un archivo real')
    expect(form).toHaveTextContent('Análisis de productos')
  })

  it('si se elige otra que no encaja, dice qué le falta y cómo sacar su archivo', async () => {
    const { region } = await open()

    await userEvent.click(within(region).getByRole('radio', { name: 'Shopify: pedidos' }))

    const other = within(region).getByRole('region', { name: 'Shopify: pedidos' })
    expect(other).toHaveTextContent('le falta «Lineitem price»')
    expect(other).toHaveTextContent('Pulsa «Exportar».')
    expect(within(region).queryByRole('button', { name: /Continuar con/ })).not.toBeInTheDocument()
    expect(within(other).getByRole('button', { name: 'Decir qué es cada columna' })).toBeInTheDocument()
  })

  it('«De otro programa» lleva a decir qué es cada columna', async () => {
    const { region } = await open()

    await userEvent.click(within(region).getByRole('radio', { name: 'De otro programa o de una hoja de cálculo' }))
    await userEvent.click(within(region).getByRole('button', { name: 'Decir qué es cada columna' }))

    expect(await screen.findByRole('heading', { name: '¿Qué es cada columna?' })).toBeInTheDocument()
  })

  it('pregunta lo que el archivo no dice y crea el perfil con las respuestas', async () => {
    const { fetch } = await open({
      'POST /companies/c1/profiles': () => json(201, profile('p9', definition.name)),
      [INSPECT]: () => json(200, inspection({ templates: found, profiles: [] })),
    })

    await userEvent.type(screen.getByLabelText('Moneda de los importes'), 'eur')
    await userEvent.type(screen.getByLabelText('IVA que llevan los importes (%)'), '10')
    await userEvent.selectOptions(screen.getByLabelText('Cómo se escriben las fechas'), '%d/%m/%Y')
    await userEvent.selectOptions(screen.getByLabelText('El estado «Frozen» es'), 'pending')
    await userEvent.click(screen.getByRole('button', { name: /Continuar con «PrestaShop/ }))

    expect(callsTo(fetch, 'POST /companies/c1/profiles')[0].json).toEqual({
      ...definition, timezone: company.timezone, currency: 'EUR', default_tax_rate: '10',
      date_format: '%d/%m/%Y', status_values: { Shipped: 'completed', Frozen: 'pending' },
    })
  })

  it('sin contestar no crea nada', async () => {
    const { fetch } = await open()

    await userEvent.click(screen.getByRole('button', { name: /Continuar con «PrestaShop/ }))

    expect(callsTo(fetch, 'POST /companies/c1/profiles')).toHaveLength(0)
  })
})
