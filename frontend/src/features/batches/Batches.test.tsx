/** Tarea 4.3: historial de cargas, página de una carga, revertir y permisos (D23, T29). */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import App from '../../App'
import { callsTo, fakeFetch, json, type Call } from '../../test/fakeApi'
import { batch, company, importingAnalyst, otherCompany, summary } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { pagesOf } from '../../test/navigation'

const reader = { ...otherCompany, id: 'c1' }
const noIssues = () => json(200, { items: [], next_cursor: null, total: 0 })

function routes(companies = [company], extra: Record<string, (call: Call) => Response> = {}) {
  return {
    'GET /companies': () => json(200, companies),
    'GET /companies/c1/imports/b1/issues': noIssues,
    'GET /companies/c1/imports/b1/overlaps': () => json(200, { lines: 0, removable: 0, batches: [] }),
    ...extra,
  }
}


describe('historial de cargas', () => {
  it('lista las cargas con su estado y enlaza a cada una', async () => {
    const fetch = fakeFetch(routes([company], {
      'GET /companies/c1/imports': () => json(200, {
        items: [batch('confirmed', { id: 'b2', source_filename: 'marzo.csv' }), batch('pending_review')],
        next_cursor: null,
      }),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas' })

    const table = await screen.findByRole('table', { name: 'Cargas' })
    const row = within(table).getByRole('row', { name: /marzo\.csv/ })
    expect(within(row).getByText('Confirmada')).toBeInTheDocument()
    expect(within(row).getByText('1.200')).toBeInTheDocument()       // filas importadas
    expect(row).toHaveTextContent(/1\.500,50\sGBP/)                   // ventas netas
    // La que espera una decisión se dice aparte, con su enlace.
    expect(screen.getByRole('link', { name: 'Revisarla' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b1')
    expect(within(row).getByRole('link', { name: 'marzo.csv' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b2')
    expect(within(table).getByText('Pendiente de revisar')).toBeInTheDocument()
    expect(within(await pagesOf('Datos')).getByRole('link', { name: 'Cargas' })).toHaveAttribute('aria-current', 'page')
  })

  it('pide más cargas por páginas', async () => {
    const fetch = fakeFetch(routes([company], {
      'GET /companies/c1/imports': (call) => json(200, call.url.searchParams.get('cursor')
        ? { items: [batch('discarded', { id: 'b9', source_filename: 'viejo.csv' })], next_cursor: null }
        : { items: [batch('confirmed')], next_cursor: 'k1' }),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas' })

    await userEvent.click(await screen.findByRole('button', { name: 'Ver más cargas' }))

    expect(await screen.findByRole('link', { name: 'viejo.csv' })).toBeInTheDocument()
    expect(callsTo(fetch, 'GET /companies/c1/imports')[1].url.searchParams.get('cursor')).toBe('k1')
    expect(screen.queryByRole('button', { name: 'Ver más cargas' })).not.toBeInTheDocument()
  })

  it('sin cargas, invita a importar', async () => {
    const fetch = fakeFetch(routes([company], {
      'GET /companies/c1/imports': () => json(200, { items: [], next_cursor: null }),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas' })

    expect(await screen.findByText(/Aún no hay cargas/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Importar un archivo' })).toHaveAttribute('href', '/empresas/c1/datos/importar')
  })
})

describe('líneas que ya están en otra carga (D69)', () => {
  const overlap = { batch_id: 'b0', source_filename: 'enero.csv', lines: 12, first_day: '2026-01-30', last_day: '2026-01-31' }
  const review = (overlaps: () => Response) => fakeFetch(routes([company], {
    'GET /companies/c1/imports/b1': () => json(200, batch('pending_review')),
    'GET /companies/c1/imports/b1/overlaps': overlaps,
    'POST /companies/c1/imports/b1/confirm': () => json(200, batch('confirmed')),
  }))

  it('avisa de cuántas, en qué carga y qué días, y deja confirmar', async () => {
    const fetch = review(() => json(200, { lines: 12, removable: 12, batches: [overlap] }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    const warning = await screen.findByRole('region', { name: 'Líneas que ya están en otra carga' })
    expect(warning).toHaveTextContent('12 de 1.200 líneas ya están en otra carga confirmada.')
    expect(warning).toHaveTextContent('enero.csv: 12 líneas, entre el 30/01/2026 y el 31/01/2026')
    expect(within(warning).getByRole('link', { name: 'enero.csv' })).toHaveAttribute('href', '/empresas/c1/datos/cargas/b0')

    // Contaría ventas dos veces: no es lo que se propone, y se pregunta antes (D135).
    expect(screen.queryByRole('button', { name: 'Confirmar la carga' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Confirmar solo las 1.188 líneas nuevas' })).toHaveClass('btn-primary')
    await userEvent.click(screen.getByRole('button', { name: 'Confirmarlas todas' }))
    const dialog = screen.getByRole('dialog', { name: '¿Contar esas ventas dos veces?' })
    expect(dialog).toHaveTextContent('12 líneas de este archivo ya están en otra carga confirmada, y se sumarán otra vez.')
    expect(callsTo(fetch, 'POST /companies/c1/imports/b1/confirm')).toHaveLength(0)
    await userEvent.click(within(dialog).getByRole('button', { name: 'Confirmarlas todas' }))
    const outcome = (await screen.findByText(/Carga confirmada/)).closest('[role=status]')
    // El botón pulsado ya no está: el foco pasa a lo que ha ocurrido (D135).
    await waitFor(() => expect(outcome).toHaveFocus())
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByRole('region', { name: 'Líneas que ya están en otra carga' })).not.toBeInTheDocument()
  })

  it('confirma solo las nuevas, sin preguntar más (D137)', async () => {
    const fetch = review(() => json(200, { lines: 12, removable: 12, batches: [overlap] }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    await userEvent.click(await screen.findByRole('button', { name: 'Confirmar solo las 1.188 líneas nuevas' }))

    expect(await screen.findByText(/Carga confirmada/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports/b1/confirm')[0].url.search).toContain('only_new=true')
  })

  it('si no trae nada nuevo, no propone confirmarla (D137)', async () => {
    renderWithApi(<App />, review(() => json(200, { lines: 1200, removable: 1200, batches: [overlap] })), { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText(/No trae ninguna venta nueva/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Confirmar solo/ })).not.toBeInTheDocument()
  })

  it('dice por qué no se confirmó sola (D138)', async () => {
    renderWithApi(<App />, fakeFetch(routes([company], {
      'GET /companies/c1/imports/b1': () => json(200, batch('pending_review', { review_reason: 'errors' })),
      'GET /companies/c1/imports/b1/overlaps': () => json(200, { lines: 0, removable: 0, batches: [] }),
    })), { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText(/No se ha confirmado sola: hay filas con errores\./)).toBeInTheDocument()
  })

  it('sin coincidencias no dice nada', async () => {
    renderWithApi(<App />, review(() => json(200, { lines: 0, removable: 0, batches: [] })), { route: '/empresas/c1/datos/cargas/b1' })

    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar la carga' })).toBeEnabled())
    expect(screen.queryByRole('region', { name: 'Líneas que ya están en otra carga' })).not.toBeInTheDocument()
  })

  it('si no se puede comprobar, lo dice y no impide confirmar', async () => {
    renderWithApi(<App />, review(() => json(500, { detail: 'error' })), { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText(/No se ha podido comprobar/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Confirmar la carga' })).toBeEnabled()
  })
})

describe('página de una carga', () => {
  it.each([[3, true], [null, false]])('dice cuántas líneas vienen sin coste solo si el perfil lo lee (D79): %s',
    async (lines_without_cost, shown) => {
      renderWithApi(<App />, fakeFetch(routes([company], {
        'GET /companies/c1/imports/b1': () => json(200, batch('confirmed', { summary: summary({ lines_without_cost }) })),
      })), { route: '/empresas/c1/datos/cargas/b1' })

      await screen.findByText('Líneas sin cliente')
      const term = screen.queryByText('Ventas, anulaciones y devoluciones sin coste')
      expect(term !== null).toBe(shown)
      if (term) expect(term.nextElementSibling).toHaveTextContent('3')
    })

  it('revierte una carga confirmada tras confirmarlo en una ventana', async () => {
    const fetch = fakeFetch(routes([company], {
      'GET /companies/c1/imports/b1': () => json(200, batch('confirmed')),
      'POST /companies/c1/imports/b1/revert': () => json(200, batch('reverted')),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByRole('heading', { level: 1, name: 'ventas.csv' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Revertir la carga' }))

    const dialog = screen.getByRole('dialog', { name: /Revertir la carga/ })
    expect(dialog).toHaveTextContent('1.200 líneas')
    expect(dialog).toHaveTextContent('no se puede deshacer')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports/b1/revert')).toHaveLength(0)

    await userEvent.click(screen.getByRole('button', { name: 'Revertir la carga' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Revertir la carga' }))

    expect(await screen.findByText(/Carga revertida/)).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports/b1/revert')).toHaveLength(1)
  })

  it('si la API no deja revertir, lo explica en la ventana', async () => {
    const fetch = fakeFetch(routes([company], {
      'GET /companies/c1/imports/b1': () => json(200, batch('confirmed')),
      'POST /companies/c1/imports/b1/revert': () => json(409, { detail: 'la carga ya no está confirmada' }),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    await userEvent.click(await screen.findByRole('button', { name: 'Revertir la carga' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Revertir la carga' }))

    expect(await within(screen.getByRole('dialog')).findByRole('alert')).toHaveTextContent('ya no está confirmada')
  })

  it('una carga de otra empresa o inexistente da el error de la API', async () => {
    const fetch = fakeFetch(routes([company], {
      'GET /companies/c1/imports/b1': () => json(404, { detail: 'carga no encontrada' }),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByRole('alert')).toHaveTextContent('Carga no encontrada')
    expect(screen.getByRole('link', { name: '← Cargas' })).toHaveAttribute('href', '/empresas/c1/datos/cargas')
  })
})

describe('página de una carga (revisión de la experiencia, entrada 47)', () => {
  it('una carga fallida ofrece importar otro archivo con el mismo perfil', async () => {
    const failed = batch('failed', { failure_reason: 'faltan columnas en el archivo: Fecha.' })
    const fetch = fakeFetch(routes([company], { 'GET /companies/c1/imports/b1': () => json(200, failed) }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText(/faltan columnas/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Importar otro archivo' }))
      .toHaveAttribute('href', '/empresas/c1/datos/importar')
  })

  it('mientras se procesa, avisa de que puede tardar y de que se puede salir', async () => {
    const fetch = fakeFetch(routes([company], { 'GET /companies/c1/imports/b1': () => json(200, batch('processing')) }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText(/si es muy grande, unos minutos/)).toBeInTheDocument()
    expect(screen.getByText(/la carga sigue sola/)).toBeInTheDocument()
  })

  it.each([[0, /suele empezar en unos segundos/], [12, /Lleva 12 minutos esperando/]])(
    'en cola, dice cuánto suele tardar y, si tarda de más, a quién avisar: %s min', async (minutes, text) => {
      const queued = batch('queued', { created_at: new Date(Date.now() - minutes * 60_000 - 1000).toISOString() })
      renderWithApi(<App />, fakeFetch(routes([company], { 'GET /companies/c1/imports/b1': () => json(200, queued) })),
                    { route: '/empresas/c1/datos/cargas/b1' })

      expect(await screen.findByText(text)).toBeInTheDocument()
      expect(document.body).not.toHaveTextContent(/python|worker/)
      const help = screen.queryByRole('link', { name: 'avísanos desde «Ayuda»' })
      if (minutes) expect(help).toHaveAttribute('href', '/empresas/c1/ayuda')
      else expect(help).not.toBeInTheDocument()
    })

  it('al confirmarla, enlaza con lo que ha cambiado, en los días de sus ventas', async () => {
    renderWithApi(<App />, fakeFetch(routes([company], { 'GET /companies/c1/imports/b1': () => json(200, batch('confirmed')) })),
                  { route: '/empresas/c1/datos/cargas/b1' })

    const changed = await screen.findByRole('navigation', { name: /Lo que ha cambiado/ })
    const days = '?desde=2010-12-01&hasta=2011-12-09'
    expect(within(changed).getAllByRole('link').map((link) => link.getAttribute('href')))
      .toEqual([`/empresas/c1${days}`, `/empresas/c1/productos${days}`, `/empresas/c1/clientes${days}`])
    // Ya no hay nada que decidir: los pasos de importar no salen.
    expect(screen.queryByRole('list', { name: 'Pasos' })).not.toBeInTheDocument()
  })
})

describe('permisos (T29)', () => {
  it('un lector no ve Importar ni puede decidir sobre una carga', async () => {
    const fetch = fakeFetch(routes([reader], {
      'GET /companies/c1/imports/b1': () => json(200, batch('pending_review')),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText('Pendiente de revisar')).toBeInTheDocument()
    expect(within(await pagesOf('Datos')).queryByRole('link', { name: 'Importar' })).not.toBeInTheDocument()
    expect(within(await pagesOf('Datos')).getByRole('link', { name: 'Cargas' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirmar la carga' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Descartar la carga' })).not.toBeInTheDocument()
  })

  it('un lector no puede revertir', async () => {
    const fetch = fakeFetch(routes([reader], {
      'GET /companies/c1/imports/b1': () => json(200, batch('confirmed')),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText(/Carga confirmada/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Revertir la carga' })).not.toBeInTheDocument()
  })

  it('un analista al que la empresa deja importar ve «Importar» y decide sobre la carga (D48)', async () => {
    const fetch = fakeFetch(routes([importingAnalyst], {
      'GET /companies/c1/imports/b1': () => json(200, batch('pending_review')),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByRole('button', { name: 'Confirmar la carga' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Descartar la carga' })).toBeInTheDocument()
    expect(within(await pagesOf('Datos')).getByRole('link', { name: 'Importar' })).toBeInTheDocument()
  })

  it('ese analista no puede revertir, pero sí importar otro archivo (D48)', async () => {
    const fetch = fakeFetch(routes([importingAnalyst], {
      'GET /companies/c1/imports/b1': () => json(200, batch('confirmed')),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByRole('link', { name: 'Importar otro archivo' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Revertir la carga' })).not.toBeInTheDocument()
  })

  it('lo que se enseña sale de los permisos de la API, no del rol', async () => {
    // Un analista sin el ajuste: mismo rol que el anterior, pero solo puede consultar.
    const analyst = { ...importingAnalyst, analysts_can_import: false, permissions: ['view' as const] }
    const fetch = fakeFetch(routes([analyst], {
      'GET /companies/c1/imports/b1': () => json(200, batch('pending_review')),
    }))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/cargas/b1' })

    expect(await screen.findByText('Pendiente de revisar')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirmar la carga' })).not.toBeInTheDocument()
    expect(within(await pagesOf('Datos')).queryByRole('link', { name: 'Importar' })).not.toBeInTheDocument()
  })

  it('a un analista sin el ajuste le dice quién puede permitirle importar (D49)', async () => {
    const analyst = { ...importingAnalyst, analysts_can_import: false, permissions: ['view' as const] }
    renderWithApi(<App />, fakeFetch(routes([analyst])), { route: '/empresas/c1/datos/importar' })

    expect(await screen.findByText(/Tu rol \(Analista\) no permite importar/))
      .toHaveTextContent('El propietario puede permitir que los analistas importen, en «Miembros».')
  })

  it('un lector que abre la dirección de importar recibe una explicación', async () => {
    const fetch = fakeFetch(routes([reader]))
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/importar' })

    expect(await screen.findByText(/Tu rol \(Lector\) no permite importar/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Elegir un archivo CSV o Excel')).not.toBeInTheDocument()
  })
})
