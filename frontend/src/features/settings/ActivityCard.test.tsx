/** El registro de actividad en «Ajustes» (D116). */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { company } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ActivityCard } from './ActivityCard'

const URL_ = 'GET /companies/c1/activity'
const entry = (id: string, more: object) => ({
  id, created_at: '2026-03-02T10:00:00Z', user_name: 'Ana', action: 'member.role_changed',
  target: 'Luis', detail: 'analyst', ...more,
})
const answer = (call: Call) => json(200, call.url.searchParams.get('cursor')
  ? { items: [entry('2', { user_name: null, action: 'note.created', target: '', detail: '2026-03-01/2026-03-01' })], next_cursor: null }
  : { items: [entry('1', {})], next_cursor: 'sigue' })

describe('registro de actividad', () => {
  it('se pide al abrirlo, se lee en español y sigue por páginas', async () => {
    const fetch = fakeFetch({ [URL_]: answer })
    renderWithApi(<ActivityCard company={company} />, fetch)
    expect(callsTo(fetch, URL_)).toHaveLength(0)

    await userEvent.click(screen.getByRole('button', { name: 'Ver la actividad' }))
    const list = await screen.findByRole('list', { name: 'Actividad' })
    expect(list).toHaveTextContent('Ana · Cambió el rol de una persona')
    expect(list).toHaveTextContent('Luis · Analista')

    await userEvent.click(screen.getByRole('button', { name: 'Ver más actividad' }))
    await within(list).findByText(/Escribió una nota/)
    expect(list).toHaveTextContent('Usuario eliminado')
    expect(list).toHaveTextContent('01/03/2026')

    await userEvent.selectOptions(screen.getByLabelText('Tipo de actividad'), 'note')
    await screen.findByRole('list', { name: 'Actividad' })
    expect(callsTo(fetch, URL_).at(-1)!.url.searchParams.get('kind')).toBe('note')
  })
})
