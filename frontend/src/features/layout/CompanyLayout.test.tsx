/** La navegación según el tamaño de la pantalla (T51 y T57): ordenador, tablet y móvil. */

import { cleanup, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useSearchParams } from 'react-router'
import { beforeEach, describe, expect, it } from 'vitest'
import App, { SELECTED_COMPANY_KEY } from '../../App'
import type { Company } from '../../api/types'
import { fakeFetch, json } from '../../test/fakeApi'
import { company, otherCompany } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { linkNames, pagesOf, sections, support } from '../../test/navigation'
import { setScreen } from '../../test/screen'
import { AuthGate } from '../auth/AuthGate'
import { CompanyLayout } from './CompanyLayout'

const ana = { id: 'u1', email: 'ana@tienda.example', display_name: 'Ana', shared: false }

function open(route = '/empresas/c1/datos/cargas', opened: Company = company, extra = {}) {
  const fetch = fakeFetch({
    'GET /auth/me': () => json(200, ana),
    'GET /companies': () => json(200, [opened, otherCompany]),
    'GET /companies/c1/imports': () => json(200, { items: [], next_cursor: null }),
    'GET /companies/c1/indicators/coverage': () => json(200, { timezone: 'Europe/Madrid', first_day: null, last_day: null }),
    'GET /companies/c1/profiles': () => json(200, []),
    'GET /companies/c1/api-keys': () => json(200, []),
    'GET /companies/c1/assistant-keys': () => json(200, []),
    'GET /companies/c1/benchmark': () => json(200, { sector: null, sectors: [], month: null, by_currency: [] }),
    'GET /profile-templates': () => json(200, []),
    'GET /companies/c1/members': () => json(200, []),
    'GET /companies/c1/invitations': () => json(200, []),
    ...extra,
  })
  renderWithApi(<AuthGate><App /></AuthGate>, fetch, { route })
}

describe('en un ordenador', () => {
  it('arriba van las cinco secciones y las de apoyo, y debajo, las pantallas de la abierta', async () => {
    open()
    expect(linkNames(await sections())).toEqual(['Hoy', 'Ventas', 'Productos', 'Clientes', 'Informes'])
    expect(linkNames(await support())).toEqual(['Datos', 'Ajustes', 'Ayuda'])
    expect(linkNames(await pagesOf('Datos'))).toEqual(['Importar', 'Cargas', 'Cuadrar con tu programa'])
    // La sección abierta se marca también cuando la pantalla no es la primera.
    expect(within(await support()).getByRole('link', { name: 'Datos' })).toHaveAttribute('aria-current', 'true')
    expect(within(await pagesOf('Datos')).getByRole('link', { name: 'Cargas' })).toHaveAttribute('aria-current', 'page')
  })

  it('«Tiendas, marcas y pagos» solo sale si las ventas traen esos datos (D80)', async () => {
    open('/empresas/c1/ventas/paises')
    expect(linkNames(await pagesOf('Ventas'))).toEqual(['Países', 'Horarios', 'Devoluciones'])
    cleanup()
    open('/empresas/c1/ventas/paises', company, { 'GET /companies/c1/origins/values': () => json(200, {
      dimensions: [{ dimension: 'store', values: [{ key: 'label:centro', name: 'Centro' }] }] }) })
    await screen.findByRole('link', { name: 'Tiendas, marcas y pagos' })
    expect(within(await sections()).getByRole('link', { name: 'Ventas' })).toHaveAttribute('href', '/empresas/c1/ventas/tiendas')
  })
})

describe('en un móvil', () => {
  beforeEach(() => setScreen('phone'))

  it('deja cuatro secciones a mano y el resto en «Más»', async () => {
    open()
    const nav = await sections()
    expect(linkNames(nav)).toEqual(['Hoy', 'Ventas', 'Productos', 'Clientes'])
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await userEvent.click(within(nav).getByRole('button', { name: 'Más' }))

    const sheet = screen.getByRole('dialog', { name: 'Más' })
    expect(linkNames(within(sheet).getByRole('navigation', { name: 'Más secciones' })))
      .toEqual(['Informe del mes', 'Informes a medida', 'Impuestos', 'Importar', 'Cargas', 'Cuadrar con tu programa', 'Empresa', 'Objetivos',
        'Archivos', 'Conexiones', 'Miembros', 'Copia y borrado', 'Ayuda'])
    expect(within(sheet).getByText('Empresa de demostración')).toBeInTheDocument()
    expect(within(sheet).getByRole('button', { name: 'Cambiar de empresa' })).toBeInTheDocument()
    expect(within(sheet).getByRole('button', { name: 'Cerrar sesión' })).toBeInTheDocument()
  })

  it('«Más» se marca como la sección actual cuando la abierta está dentro', async () => {
    open('/empresas/c1/datos/cargas')
    expect(within(await sections()).getByRole('button', { name: 'Más' })).toHaveAttribute('aria-current', 'true')
  })

  it('«Más» se cierra al ir a una sección, con «Cerrar» y con Escape', async () => {
    open('/empresas/c1/datos/cargas')
    const more = within(await sections()).getByRole('button', { name: 'Más' })

    await userEvent.click(more)
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('link', { name: 'Importar' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Importar un archivo de ventas' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await userEvent.click(more)
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Cerrar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await userEvent.click(more)
    screen.getByRole('dialog').dispatchEvent(new Event('cancel', { cancelable: true }))
    expect(await sections()).toBeInTheDocument()
    await screen.findByRole('button', { name: 'Más', expanded: false })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('el nombre de la empresa, arriba, también abre «Más»', async () => {
    open()
    await userEvent.click(await screen.findByRole('button', { name: /Empresa de demostración/ }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Cambiar de empresa' }))

    expect(await screen.findByRole('heading', { name: 'Elige una empresa' })).toBeInTheDocument()
    expect(localStorage.getItem(SELECTED_COMPANY_KEY)).toBeNull()
  })

  it('un lector no ve en «Más» lo que no puede abrir', async () => {
    open('/empresas/c1/datos/cargas', { ...company, role: 'reader', permissions: ['view'] })
    await userEvent.click(within(await sections()).getByRole('button', { name: 'Más' }))
    expect(linkNames(screen.getByRole('navigation', { name: 'Más secciones' }))).toEqual(['Informe del mes', 'Informes a medida', 'Impuestos',
      'Cargas', 'Cuadrar con tu programa', 'Miembros', 'Ayuda'])
  })
})

describe('en una tablet', () => {
  beforeEach(() => setScreen('tablet'))

  it('las cinco secciones están a la vista, y lo demás, en «Más»', async () => {
    open()
    expect(linkNames(await sections())).toEqual(['Hoy', 'Ventas', 'Productos', 'Clientes', 'Informes'])

    await userEvent.click(screen.getByRole('button', { name: 'Más' }))

    const sheet = screen.getByRole('dialog', { name: 'Más' })
    expect(linkNames(within(sheet).getByRole('navigation', { name: 'Más secciones' })))
      .toEqual(['Importar', 'Cargas', 'Cuadrar con tu programa', 'Empresa', 'Objetivos',
        'Archivos', 'Conexiones', 'Miembros', 'Copia y borrado', 'Ayuda'])
    expect(within(sheet).getByRole('button', { name: 'Cambiar de empresa' })).toBeInTheDocument()
    expect(within(sheet).getByText('ana@tienda.example')).toBeInTheDocument()
  })
})

describe('al cambiar de tamaño', () => {
  it('no se pierde lo que se estaba haciendo en la página', async () => {
    setScreen('tablet')
    open('/empresas/c1/datos/importar')
    const heading = await screen.findByRole('heading', { level: 1, name: 'Importar un archivo de ventas' })

    setScreen('phone')
    expect(linkNames(await sections())).toHaveLength(4)
    // El mismo elemento, no otro igual: la página no se ha vuelto a montar.
    expect(screen.getByRole('heading', { level: 1 })).toBe(heading)

    setScreen('phone-landscape')
    expect(linkNames(await sections())).toHaveLength(4)
    expect(screen.getByRole('heading', { level: 1 })).toBe(heading)
  })
})

describe('al cambiar de sección', () => {
  it('la nueva empieza por arriba', async () => {
    open()
    await userEvent.click(within(await pagesOf('Datos')).getByRole('link', { name: 'Importar' }))
    await screen.findByRole('heading', { level: 1, name: 'Importar un archivo de ventas' })
    document.documentElement.scrollTop = 400

    await userEvent.click(within(await pagesOf('Datos')).getByRole('link', { name: 'Cargas' }))
    expect(await screen.findByRole('heading', { level: 1, name: /cargas/i })).toBeInTheDocument()
    expect(document.documentElement.scrollTop).toBe(0)
  })

  it('cambiar un filtro que va en la dirección no mueve la página', async () => {
    function Filters() {
      const [params, setParams] = useSearchParams()
      return <button type="button" onClick={() => setParams({ pais: 'es' })}>País: {params.get('pais') ?? 'todos'}</button>
    }
    renderWithApi(
      <Routes>
        <Route path="/empresas/:companyId" element={<CompanyLayout companies={[company]} />}>
          <Route path="ventas/paises" element={<Filters />} />
        </Route>
      </Routes>, fakeFetch({}), { route: '/empresas/c1/ventas/paises' })
    // Como tras recargar: la primera navegación es el propio cambio de filtro.
    document.documentElement.scrollTop = 400

    await userEvent.click(screen.getByRole('button', { name: 'País: todos' }))

    expect(screen.getByRole('button', { name: 'País: es' })).toBeInTheDocument()
    expect(document.documentElement.scrollTop).toBe(400)
  })
})
