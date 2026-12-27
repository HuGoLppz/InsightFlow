/** «Ajustes»: las claves para preguntar desde un asistente de IA (D109). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { AssistantKey, Company } from '../../api/types'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { AssistantKeysCard } from './AssistantKeysCard'
import { ConnectAssistant } from './ConnectAssistant'

const key: AssistantKey = {
  id: 'k1', name: 'Claude', include_customers: false, created_by_name: 'Olga',
  created_at: '2026-12-20T10:00:00+00:00', last_used_at: null, revoked_at: null, status: 'active',
}

function open(keys: AssistantKey[], shown: Company = company) {
  const fetch = fakeFetch({
    'GET /companies/c1/assistant-keys': () => json(200, keys),
    'POST /companies/c1/assistant-keys': () => json(201, { ...key, id: 'k2', name: 'Nueva', key: 'ifa_secreta' }),
    'DELETE /companies/c1/assistant-keys/k1': () => new Response(null, { status: 204 }),
  })
  renderWithApi(<AssistantKeysCard company={shown} />, fetch)
  return fetch
}

describe('claves de asistente', () => {
  it('nace sin clientes y enseña la clave una vez', async () => {
    const fetch = open([])
    expect(await screen.findByText(/ningún asistente puede consultar esta empresa/)).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Incluir a los clientes, uno a uno' })).not.toBeChecked()

    await userEvent.type(screen.getByLabelText('Nombre de la clave de asistente'), 'Nueva')
    await userEvent.click(screen.getByRole('button', { name: 'Crear la clave de asistente' }))

    expect(await screen.findByLabelText('Clave de asistente nueva')).toHaveValue('ifa_secreta')
    expect(callsTo(fetch, 'POST /companies/c1/assistant-keys')[0].json)
      .toEqual({ name: 'Nueva', include_customers: false })
  })

  it('incluye a los clientes solo si se marca, y avisa de que son datos personales', async () => {
    const fetch = open([])
    const check = screen.getByRole('checkbox', { name: 'Incluir a los clientes, uno a uno' })
    expect(check).toHaveAccessibleDescription(/Son datos personales/)

    await userEvent.click(check)
    await userEvent.type(screen.getByLabelText('Nombre de la clave de asistente'), 'Nueva')
    await userEvent.click(screen.getByRole('button', { name: 'Crear la clave de asistente' }))
    await screen.findByLabelText('Clave de asistente nueva')

    expect(callsTo(fetch, 'POST /companies/c1/assistant-keys')[0].json)
      .toEqual({ name: 'Nueva', include_customers: true })
    // La siguiente vuelve a nacer sin ellos.
    expect(check).not.toBeChecked()
  })

  it('dice qué incluye cada una y si ya no funciona, y revoca después de confirmarlo', async () => {
    const fetch = open([key, { ...key, id: 'k3', name: 'Vieja', include_customers: true, status: 'without_owner' }])
    const item = await screen.findByRole('listitem', { name: 'Claude' })
    expect(item).toHaveTextContent('Solo cifras agrupadas · sin usar')
    const old = screen.getByRole('listitem', { name: 'Vieja' })
    expect(old).toHaveTextContent('Con clientes')
    expect(old).toHaveTextContent('Sin efecto')

    await userEvent.click(within(item).getByRole('button', { name: 'Revocar «Claude»' }))
    await userEvent.click(screen.getByRole('button', { name: 'Revocar la clave' }))

    expect(callsTo(fetch, 'DELETE /companies/c1/assistant-keys/k1')).toHaveLength(1)
  })

  it('al acabar la prueba se pueden revocar, pero no crear', async () => {
    open([key], { ...company, trial: { ends_at: '2020-01-01T00:00:00+00:00', days_left: 0 } })

    expect(await screen.findByRole('button', { name: 'Revocar «Claude»' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Crear la clave de asistente' })).not.toBeInTheDocument()
  })
})

describe('cómo conectarlo', () => {
  it('avisa si la dirección no se puede abrir desde internet', () => {
    const { unmount } = renderWithApi(<ConnectAssistant url="http://localhost:5173/api/mcp" />, fakeFetch({}))
    expect(screen.getByText(/solo funciona en tu ordenador o en tu red/)).toBeInTheDocument()
    unmount()

    renderWithApi(<ConnectAssistant url="https://ventas.example/api/mcp" />, fakeFetch({}))
    expect(screen.queryByText(/solo funciona en tu ordenador o en tu red/)).not.toBeInTheDocument()
    expect(screen.getByLabelText('Orden para Claude Code')).toHaveTextContent(
      'insightflow https://ventas.example/api/mcp --header "Authorization: Bearer TU_CLAVE"')
  })
})
