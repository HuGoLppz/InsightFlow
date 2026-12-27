/** Ayuda y contacto (D98): las dudas por grupos, el filtro, el correo de contacto y las rutas. */

import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../../App'
import { Root } from '../../Root'
import { fakeFetch, json } from '../../test/fakeApi'
import { otherCompany } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { setScreen } from '../../test/screen'
import { HelpPage } from './HelpPage'
import { helpGroups } from './content'

const EMAIL = 'soporte@insightflow.example'
const HREF = 'mailto:soporte@insightflow.example?subject=Ayuda%20con%20InsightFlow'
const search = () => screen.getByRole('searchbox', { name: 'Buscar en las dudas' })
const questions = () => helpGroups.flatMap((group) => group.items.map((item) => item.question))

describe('contenido de la ayuda', () => {
  it('tiene entre 15 y 30 dudas, en los cinco grupos', () => {
    expect(questions().length).toBeGreaterThanOrEqual(15)
    expect(questions().length).toBeLessThanOrEqual(30)
    expect(helpGroups.map((group) => group.title)).toEqual([
      'Importar ventas', 'Entender las cifras', 'Clientes y productos', 'Cuenta y equipo', 'Privacidad y tus datos',
    ])
  })

  it('enseña cada grupo con sus dudas plegadas', () => {
    const { container } = renderWithApi(<HelpPage contactEmail={EMAIL} />, fakeFetch({}))
    for (const group of helpGroups) {
      expect(screen.getByRole('heading', { name: group.title })).toBeInTheDocument()
    }
    expect(container.querySelectorAll('details')).toHaveLength(questions().length)
    expect(container.querySelectorAll('details[open]')).toHaveLength(0)
  })
})

describe('filtro de la ayuda', () => {
  it('muestra solo las dudas que coinciden, sin distinguir tildes ni mayúsculas', async () => {
    renderWithApi(<HelpPage contactEmail={EMAIL} />, fakeFetch({}))
    await userEvent.type(search(), 'COMO DESHAGO')
    expect(screen.getByText('¿Cómo deshago una importación?')).toBeInTheDocument()
    expect(screen.queryByText('¿Qué son las ventas netas?')).not.toBeInTheDocument()
  })

  it('avisa cuando no hay ninguna duda que coincida, y al borrar el texto vuelven todas', async () => {
    const { container } = renderWithApi(<HelpPage contactEmail={EMAIL} />, fakeFetch({}))
    await userEvent.type(search(), 'zzzz')
    expect(screen.getByRole('status')).toHaveTextContent('No hay dudas que coincidan con «zzzz».')
    expect(container.querySelectorAll('details')).toHaveLength(0)
    await userEvent.clear(search())
    expect(container.querySelectorAll('details')).toHaveLength(questions().length)
  })
})

describe('contacto', () => {
  it('con la dirección, enlaza un correo con el asunto y sin datos de nadie', () => {
    renderWithApi(<HelpPage contactEmail={EMAIL} />, fakeFetch({}))
    expect(screen.getByRole('link', { name: 'Escribir por correo' })).toHaveAttribute('href', HREF)
    expect(screen.getByText(EMAIL)).toBeInTheDocument()
  })

  it('sin dirección, no enlaza nada y pide escribir a quien dio el acceso', () => {
    renderWithApi(<HelpPage contactEmail={null} />, fakeFetch({}))
    expect(screen.queryByRole('link', { name: 'Escribir por correo' })).not.toBeInTheDocument()
    expect(screen.getByText(/escribe a quien te dio acceso/i)).toBeInTheDocument()
  })
})

describe('rutas', () => {
  it('/ayuda es pública: se ve sin haber entrado', async () => {
    renderWithApi(<Root />, fakeFetch({}), { route: '/ayuda' })
    expect(await screen.findByRole('heading', { name: 'Ayuda' })).toBeInTheDocument()
  })

  it('/entrar enlaza la ayuda', async () => {
    renderWithApi(<Root />, fakeFetch({ 'GET /auth/me': () => json(401, { detail: 'Inicia sesión para continuar.' }) }),
      { route: '/entrar' })
    expect(await screen.findByRole('link', { name: 'Ayuda y contacto' })).toHaveAttribute('href', '/ayuda')
  })

  it('dentro de una empresa, «Ayuda» está en el grupo Empresa para cualquier rol', async () => {
    renderWithApi(<App />, fakeFetch({
      'GET /companies': () => json(200, [otherCompany]),
      'GET /auth/me': () => json(200, { id: 'u1', email: 'lector@example.com', display_name: 'Lucía' }),
    }), { route: '/empresas/c2/ayuda' })
    const nav = await screen.findByRole('navigation', { name: 'Secciones' })
    const group = within(nav).getByRole('group', { name: 'Empresa' })
    expect(within(group).getByRole('link', { name: 'Ayuda' })).toHaveAttribute('href', '/empresas/c2/ayuda')
    expect(await screen.findByRole('heading', { name: 'Ayuda' })).toBeInTheDocument()
  })

  it('en el móvil, «Ayuda» no va en la barra sino en «Más»', async () => {
    setScreen('phone')
    renderWithApi(<App />, fakeFetch({
      'GET /companies': () => json(200, [otherCompany]),
      'GET /auth/me': () => json(200, { id: 'u1', email: 'lector@example.com', display_name: 'Lucía' }),
    }), { route: '/empresas/c2/ayuda' })
    const nav = await screen.findByRole('navigation', { name: 'Secciones' })
    expect(within(nav).queryByRole('link', { name: 'Ayuda' })).not.toBeInTheDocument()
    await userEvent.click(within(nav).getByRole('button', { name: 'Más' }))
    expect(within(screen.getByRole('navigation', { name: 'Más secciones' })).getByRole('link', { name: 'Ayuda' })).toBeInTheDocument()
  })
})
