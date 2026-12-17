/** Tarea 4.2: asistente de importación con las plantillas de perfil incluidas. */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { batch, company, issue, profile, profileSummary, summary, template } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ImportWizard } from './ImportWizard'

const POLL_MS = 5
const file = () => new File(['Fecha,Importe\n'], 'ventas.csv', { type: 'text/csv' })

const templates = [template('online_retail', 'Online Retail (UCI)'),
                   template('tpv_tienda', 'Ejemplo ficticio: TPV de tienda')]

/** Rutas para llegar al paso de subida con el perfil p1 ya creado. */
const withProfile = {
  'GET /companies/c1/profiles': () => json(200, [profileSummary('p1', 'Online Retail (UCI)')]),
  'GET /profile-templates': () => json(200, templates),
}

async function chooseProfileAndUpload() {
  await userEvent.click(await screen.findByRole('radio', { name: /Online Retail \(UCI\)/ }))
  await userEvent.click(screen.getByRole('button', { name: 'Usar este perfil' }))
  await userEvent.upload(await screen.findByLabelText('Archivo CSV o Excel'), file())
  await userEvent.click(screen.getByRole('button', { name: 'Subir archivo' }))
}

describe('paso 1: perfil', () => {
  it('usa un perfil de la empresa', async () => {
    const fetch = fakeFetch(withProfile)
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await userEvent.click(await screen.findByRole('radio', { name: /Online Retail \(UCI\)/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Usar este perfil' }))

    expect(await screen.findByLabelText('Archivo CSV o Excel')).toBeInTheDocument()
    expect(screen.getByText(/Perfil: Online Retail \(UCI\)/)).toBeInTheDocument()
  })

  it('solo ofrece las plantillas que la empresa aún no tiene como perfil', async () => {
    const fetch = fakeFetch(withProfile)
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    const offered = await screen.findByRole('region', { name: 'Crear un perfil desde una plantilla' })
    expect(within(offered).getByRole('button', { name: /TPV de tienda/ })).toBeInTheDocument()
    expect(within(offered).queryByRole('button', { name: /Online Retail/ })).not.toBeInTheDocument()
  })

  it('crea un perfil desde una plantilla y pasa a subir el archivo', async () => {
    let profiles: unknown[] = []
    const fetch = fakeFetch({
      'GET /companies/c1/profiles': () => json(200, profiles),
      'GET /profile-templates': () => json(200, templates),
      'POST /companies/c1/profiles': () => {
        profiles = [profileSummary('p2', 'Ejemplo ficticio: TPV de tienda')]
        return json(201, profile('p2', 'Ejemplo ficticio: TPV de tienda'))
      },
    })
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    expect(await screen.findByText(/La empresa aún no tiene perfiles/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /TPV de tienda/ }))

    expect(await screen.findByText(/Perfil: Ejemplo ficticio: TPV de tienda/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/profiles')[0].json).toEqual(templates[1].definition)
  })

  it('muestra por qué no se pudo crear el perfil', async () => {
    const fetch = fakeFetch({
      'GET /companies/c1/profiles': () => json(200, []),
      'GET /profile-templates': () => json(200, templates),
      'POST /companies/c1/profiles': () => json(403, { detail: 'Tu rol no permite gestionar perfiles' }),
    })
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await userEvent.click(await screen.findByRole('button', { name: /TPV de tienda/ }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Tu rol no permite gestionar perfiles')
  })
})

describe('paso 2: subir el archivo', () => {
  it('sube el archivo con el perfil elegido y sigue la carga', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      'POST /companies/c1/imports': () => json(202, batch('queued')),
      'GET /companies/c1/imports/b1': () => json(200, batch('queued')),
    })
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()

    expect(await screen.findByText(/En cola/)).toBeInTheDocument()
    const sent = callsTo(fetch, 'POST /companies/c1/imports')[0].form!
    expect((sent.get('file') as File).name).toBe('ventas.csv')
    expect(sent.get('profile_id')).toBe('p1')
    expect(sent.get('allow_duplicate_file')).toBeNull()
  })

  it('avisa de un archivo ya importado y permite subirlo de todas formas', async () => {
    let attempts = 0
    const fetch = fakeFetch({
      ...withProfile,
      'POST /companies/c1/imports': () => (++attempts === 1
        ? json(409, { detail: 'Este archivo ya se importó en la carga b0', previous_batch_id: 'b0' })
        : json(202, batch('queued'))),
      'GET /companies/c1/imports/b1': () => json(200, batch('queued')),
    })
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()
    expect(await screen.findByRole('alert')).toHaveTextContent('Este archivo ya se importó')
    await userEvent.click(screen.getByRole('button', { name: 'Importarlo de todas formas' }))

    expect(await screen.findByText(/En cola/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports')[1].form!.get('allow_duplicate_file')).toBe('true')
  })

  it('muestra el motivo si la API rechaza la subida', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      'POST /companies/c1/imports': () => json(429, { detail: 'La empresa tiene 10 importaciones sin terminar' }),
    })
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()

    expect(await screen.findByRole('alert')).toHaveTextContent('10 importaciones sin terminar')
    expect(screen.queryByRole('button', { name: 'Importarlo de todas formas' })).not.toBeInTheDocument()
  })
})

describe('pasos 3 y 4: seguir, revisar y decidir', () => {
  function processedRoutes(states: ReturnType<typeof batch>[], extra = {}) {
    let polls = 0
    return {
      ...withProfile,
      'POST /companies/c1/imports': () => json(202, batch('queued')),
      'GET /companies/c1/imports/b1': () => json(200, states[Math.min(polls++, states.length - 1)]),
      'GET /companies/c1/imports/b1/issues': () => json(200, { total: 0, items: [], next_cursor: null }),
      ...extra,
    }
  }

  it('consulta el estado hasta que la carga se procesa y muestra el resumen', async () => {
    const fetch = fakeFetch(processedRoutes([batch('queued'), batch('processing'), batch('pending_review')]))
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()

    expect(await screen.findByText(/Pendiente de revisar/)).toBeInTheDocument()
    const rows = screen.getByRole('table', { name: 'Filas del archivo' })
    expect(within(rows).getByRole('cell', { name: '1.234' })).toBeInTheDocument()   // leídas
    expect(within(rows).getByRole('cell', { name: '1.200' })).toBeInTheDocument()   // importadas
    expect(screen.getByText(/01\/12\/2010, 09:26/)).toBeInTheDocument()             // hora de Madrid
    const types = screen.getByRole('table', { name: 'Líneas por tipo' })
    expect(within(types).getByRole('row', { name: /Ventas 1.150 10.500,50\sEUR/ })).toBeInTheDocument()
    expect(within(types).getByRole('row', { name: /Devoluciones 50 -320,25\sEUR/ })).toBeInTheDocument()
  })

  it('no muestra importes por tipo si el archivo tiene varias monedas (D24)', async () => {
    const mixed = batch('pending_review', { summary: summary({ currencies: ['EUR', 'GBP'] }) })
    const fetch = fakeFetch(processedRoutes([mixed]))
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()

    const types = await screen.findByRole('table', { name: 'Líneas por tipo' })
    expect(within(types).queryByText(/10.500/)).not.toBeInTheDocument()
    expect(screen.getByText(/varias monedas/)).toBeInTheDocument()
  })

  it('confirma la carga', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/confirm': () => json(200, batch('confirmed')),
    }))
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Confirmar la carga' }))

    expect(await screen.findByText(/Carga confirmada/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports/b1/confirm')).toHaveLength(1)
  })

  it('descarta la carga', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/discard': () => json(200, batch('discarded')),
    }))
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Descartar la carga' }))

    expect(await screen.findByText(/Carga descartada/)).toBeInTheDocument()
  })

  it('muestra el error de la API al confirmar', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/confirm': () => json(409, { detail: 'La carga ya no está pendiente' }),
    }))
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Confirmar la carga' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('La carga ya no está pendiente')
  })

  it('explica por qué falló y permite descartarla', async () => {
    const failed = batch('failed', { failure_reason: 'El archivo no tiene ninguna fila válida' })
    const fetch = fakeFetch(processedRoutes([failed]))
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()

    expect(await screen.findByText(/El archivo no tiene ninguna fila válida/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Descartar la carga' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirmar la carga' })).not.toBeInTheDocument()
  })

  it('después de terminar, permite importar otro archivo', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/confirm': () => json(200, batch('confirmed')),
    }))
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Confirmar la carga' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Importar otro archivo' }))

    expect(await screen.findByLabelText('Archivo CSV o Excel')).toBeInTheDocument()
  })
})

describe('incidencias', () => {
  it('muestra el total y las pide por páginas', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      'POST /companies/c1/imports': () => json(202, batch('pending_review')),
      'GET /companies/c1/imports/b1': () => json(200, batch('pending_review')),
      'GET /companies/c1/imports/b1/issues': ({ url }) => (url.searchParams.get('cursor') === 'next'
        ? json(200, { total: 2, items: [issue(9, 'Importe no numérico')], next_cursor: null })
        : json(200, { total: 2, items: [issue(4, 'Fecha vacía')], next_cursor: 'next' })),
    })
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()

    const issues = await screen.findByRole('table', { name: 'Incidencias' })
    expect(await within(issues).findByRole('row', { name: /Error 4 transaction_date Fecha vacía/ })).toBeInTheDocument()
    expect(screen.getByText(/2 incidencias/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Ver más incidencias' }))

    expect(await within(issues).findByText('Importe no numérico')).toBeInTheDocument()
    expect(within(issues).getByText('Fecha vacía')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ver más incidencias' })).not.toBeInTheDocument()
  })

  it('filtra por nivel', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      'POST /companies/c1/imports': () => json(202, batch('pending_review')),
      'GET /companies/c1/imports/b1': () => json(200, batch('pending_review')),
      'GET /companies/c1/imports/b1/issues': ({ url }) => (url.searchParams.get('level') === 'warning'
        ? json(200, { total: 1, items: [issue(7, 'País no reconocido', 'warning')], next_cursor: null })
        : json(200, { total: 1, items: [issue(4, 'Fecha vacía')], next_cursor: null })),
    })
    renderWithApi(<ImportWizard company={company} pollMs={POLL_MS} />, fetch)

    await chooseProfileAndUpload()
    await screen.findByText('Fecha vacía')
    await userEvent.selectOptions(screen.getByLabelText('Nivel'), 'warning')

    expect(await screen.findByText('País no reconocido')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Fecha vacía')).not.toBeInTheDocument())
  })
})
