/**
 * Asistente de importación (tarea 4.2; tarea 3 del asistente completo): primero el
 * archivo, que la API lee sin guardarlo (T36), y después el perfil con el que importarlo.
 */

import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import {
  batch, company, fit, importingAnalyst, inspection, issue, overview, profile, summary, template, templateFit,
} from '../../test/fixtures'
import type { Company } from '../../api/types'
import { Route, Routes } from 'react-router'
import type { FakeFetch } from '../../test/fakeApi'
import { renderWithApi } from '../../test/render'
import { pagesOf } from '../../test/navigation'
import App from '../../App'
import { BatchPage } from '../batches/BatchPage'
import { ImportWizard } from './ImportWizard'
import { sampleFile } from './sampleFile'

const POLL_MS = 5

/** El asistente y la página de la carga, a la que lleva al subir el archivo (T29). */
function renderWizard(fetch: FakeFetch, state?: unknown, who: Company = company) {
  return renderWithApi(
    <Routes>
      <Route path="/empresas/:companyId/datos/importar" element={<ImportWizard company={who} />} />
      <Route path="/empresas/:companyId/datos/cargas/:batchId"
             element={<BatchPage company={who} pollMs={POLL_MS} />} />
    </Routes>,
    fetch, { route: '/empresas/c1/datos/importar', state })
}
const file = () => new File(['Fecha,Importe\n'], 'ventas.csv', { type: 'text/csv' })

const templates = [template('online_retail', 'Online Retail (UCI)'),
                   template('tpv_tienda', 'Ejemplo ficticio: TPV de tienda')]

const INSPECT = 'POST /companies/c1/imports/inspect'
const OVERVIEW = 'POST /companies/c1/imports/overview'
const recognised = (name: string) => ({ name: `Lo reconocemos: «${name}»` })

/** La empresa tiene el perfil p1, que encaja con el archivo. */
const withProfile = {
  [INSPECT]: () => json(200, inspection({ profiles: [fit('p1', 'Online Retail (UCI)')] })),
  'GET /profile-templates': () => json(200, templates),
  [OVERVIEW]: () => json(200, overview()),
}

async function chooseFile() {
  await userEvent.upload(await screen.findByLabelText('Elegir un archivo CSV o Excel'), file())
}

async function chooseProfileAndUpload() {
  await chooseFile()
  await userEvent.click(await screen.findByRole('button', { name: 'Importar estas ventas' }))
}

/** Los pasos de arriba, con el que toca marcado. */
const currentStep = () => within(screen.getByRole('list', { name: 'Pasos' })).getAllByRole('listitem')
  .find((step) => step.getAttribute('aria-current') === 'step')

describe('paso 1: archivo', () => {
  it('lee el archivo al elegirlo y pasa a elegir el perfil', async () => {
    const fetch = fakeFetch(withProfile)
    renderWizard(fetch)

    await chooseFile()

    expect(await screen.findByRole('heading', recognised('Online Retail (UCI)'))).toBeInTheDocument()
    expect(currentStep()).toHaveTextContent('Ver qué trae')
    expect(screen.getByText('ventas.csv')).toBeInTheDocument()
    expect(screen.getByText('CSV · 2 columnas · 1 fila')).toBeInTheDocument()
    const sent = callsTo(fetch, INSPECT)[0].form!
    expect((sent.get('file') as File).name).toBe('ventas.csv')
    // Nada que elegir aún: la API detecta cómo leerlo.
    expect([...sent.keys()]).toEqual(['file'])
  })

  it('explica por qué no se puede leer y deja elegir otro', async () => {
    const fetch = fakeFetch({
      [INSPECT]: () => json(422, { detail: 'no se puede leer el archivo como Excel (.xlsx)' }),
      'GET /profile-templates': () => json(200, templates),
    })
    renderWizard(fetch)

    await chooseFile()

    expect(await screen.findByRole('alert')).toHaveTextContent('No se puede leer el archivo como Excel')
    expect(screen.getByLabelText('Elegir un archivo CSV o Excel')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /reconocemos|De qué programa/ })).not.toBeInTheDocument()
  })

  it('tras un error se puede volver a elegir el mismo archivo, ya corregido', async () => {
    // El navegador no avisa si se elige el archivo que ya estaba elegido: no pasaba nada.
    let fixed = false
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => (fixed ? withProfile[INSPECT]() : json(422, { detail: 'el archivo está vacío' })),
    })
    renderWizard(fetch)
    const same = file()
    const input = await screen.findByLabelText('Elegir un archivo CSV o Excel')
    await userEvent.upload(input, same)
    await screen.findByRole('alert')

    fixed = true
    await userEvent.upload(input, same)

    expect(await screen.findByRole('heading', recognised('Online Retail (UCI)'))).toBeInTheDocument()
    expect(callsTo(fetch, INSPECT)).toHaveLength(2)
  })

  it('describe un Excel con su hoja y un archivo largo sin contar todas sus filas', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({
        format: 'xlsx', sheets: ['Ventas', 'Notas'], rows_scanned: 10000, scan_complete: false,
        reading: { encoding: null, csv_delimiter: null, skip_rows: 0, sheet_name: 'Ventas' },
      })),
    })
    renderWizard(fetch)

    await chooseFile()

    expect(await screen.findByText('Excel, hoja «Ventas» · 2 columnas · más de 10.000 filas'))
      .toBeInTheDocument()
  })

  it('«Cambiar de archivo» vuelve al primer paso', async () => {
    const fetch = fakeFetch(withProfile)
    renderWizard(fetch)

    await chooseFile()
    await userEvent.click(await screen.findByRole('button', { name: 'Cambiar de archivo' }))

    expect(screen.getByLabelText('Elegir un archivo CSV o Excel')).toBeInTheDocument()
  })
})

describe('lo que trae un archivo que se reconoce (D133)', () => {
  const open = async (extra: Parameters<typeof fakeFetch>[0]) => {
    const fetch = fakeFetch({ ...withProfile, ...extra })
    renderWizard(fetch)
    await chooseFile()
    return fetch
  }

  it('dice cuánto, de qué días y cuántas ventas, antes de importarlo', async () => {
    const fetch = await open({})

    expect(await screen.findByText(/42\.991,28\s€/)).toBeInTheDocument()
    expect(screen.getByText(/13\/01\/2025.*18\/01\/2025/)).toBeInTheDocument()
    expect(screen.getByText('747')).toBeInTheDocument()
    expect(screen.getByText('en 405 pedidos')).toBeInTheDocument()
    expect(callsTo(fetch, OVERVIEW)[0].form!.get('profile_id')).toBe('p1')
    expect(callsTo(fetch, 'POST /companies/c1/imports')).toHaveLength(0)
  })

  it('con dos monedas no las suma (D24)', async () => {
    await open({ [OVERVIEW]: () => json(200, overview({ net_sales: { EUR: '100', GBP: '20' } })) })

    expect(await screen.findByText(/100,00\s€/)).toBeInTheDocument()
    expect(screen.getByText(/20,00\sGBP/)).toBeInTheDocument()
  })

  it('avisa de lo que se quedaría fuera y de que solo son las primeras filas', async () => {
    await open({ [OVERVIEW]: () => json(200, overview({ rows_with_errors: 3, rows_read: 20000, complete: false })) })

    expect(await screen.findByText(/3 filas tienen errores y se quedarían fuera/)).toBeInTheDocument()
    expect(screen.getByText(/Son las primeras 20\.000 filas/)).toBeInTheDocument()
  })

  it('si no hay ninguna venta, lo dice', async () => {
    await open({ [OVERVIEW]: () => json(200, overview({ sales: 0, orders: 0, net_sales: {}, first_transaction: null, last_transaction: null })) })

    expect(await screen.findByText(/no trae ninguna venta/)).toBeInTheDocument()
  })

  it('si el resumen falla, se puede importar igual', async () => {
    await open({ [OVERVIEW]: () => json(500, { detail: 'error' }) })

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Importar estas ventas' })).toBeEnabled()
  })
})

describe('soltar el archivo y el de muestra', () => {
  it('lee el archivo que se suelta', async () => {
    const fetch = fakeFetch(withProfile)
    renderWizard(fetch)
    const zone = (await screen.findByText('Suelta aquí el archivo con tus ventas')).closest('.dropzone')!

    fireEvent.drop(zone, { dataTransfer: { files: [file()], types: ['Files'] } })

    expect(await screen.findByRole('heading', recognised('Online Retail (UCI)'))).toBeInTheDocument()
    expect((callsTo(fetch, INSPECT)[0].form!.get('file') as File).name).toBe('ventas.csv')
  })

  it('importa varios seguidos y deja a mano el que no reconoce (D139)', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: (call) => json(200, inspection({
        profiles: (call.form!.get('file') as File).name === 'raro.csv' ? [] : [fit('p1', 'Online Retail (UCI)')] })),
      'POST /companies/c1/imports': () => json(202, batch('queued')),
    })
    renderWizard(fetch)
    const zone = (await screen.findByText('Suelta aquí el archivo con tus ventas')).closest('.dropzone')!
    const files = ['enero.csv', 'informe.pdf', 'raro.csv', 'febrero.csv'].map((name) => new File(['x'], name))
    fireEvent.drop(zone, { dataTransfer: { files, types: ['Files'] } })

    expect(await screen.findByText('Se han importado 2 archivos de 4.')).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports').map((c) => (c.form!.get('file') as File).name)).toEqual(['enero.csv', 'febrero.csv'])
    expect(screen.getByText(/«informe.pdf» no es un CSV ni un Excel/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Importarlo' }))
    expect(await screen.findByText('raro.csv')).toBeInTheDocument()
    expect(screen.queryByText('enero.csv')).not.toBeInTheDocument()
  })

  it('no sube un archivo que pasa del máximo (D135)', async () => {
    const fetch = fakeFetch(withProfile)
    renderWizard(fetch)
    const big = new File(['x'], 'todo.csv')
    Object.defineProperty(big, 'size', { value: 60 * 1024 * 1024 })
    const zone = (await screen.findByText('Suelta aquí el archivo con tus ventas')).closest('.dropzone')!
    fireEvent.drop(zone, { dataTransfer: { files: [big], types: ['Files'] } })

    expect(await screen.findByRole('alert')).toHaveTextContent('«todo.csv» ocupa 60 MB y el máximo son 50 MB.')
    expect(callsTo(fetch, INSPECT)).toHaveLength(0)
  })

  it('el de muestra lleva cabeceras que se reconocen, decimales con coma y una devolución', async () => {
    const lines = (await sampleFile().text()).replace('\ufeff', '').trim().split('\r\n')

    expect(lines[0]).toBe('Fecha;Pedido;Cliente;Código;Producto;Cantidad;Importe;Moneda')
    expect(lines[1]).toBe('13/01/2025;P-1001;C-01;A100;Camiseta azul;2;39,80;EUR')
    expect(lines.at(-1)).toContain(';-1;-4,50;')
  })
})

describe('paso 2: perfil', () => {
  it('marca el único perfil que encaja y explica por qué no encajan los demás', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({ profiles: [
        fit('p1', 'Online Retail (UCI)'),
        fit('p2', 'TPV antiguo', ['Socio', 'Tienda']),
        fit('p3', 'Exportación web', [], 'el archivo no está en la codificación «cp1252»'),
      ] })),
    })
    renderWizard(fetch)

    await chooseFile()

    expect(await screen.findByRole('heading', recognised('Online Retail (UCI)'))).toBeInTheDocument()
    expect(screen.queryByRole('group', { name: /Cuál es/ })).not.toBeInTheDocument()
    await userEvent.click(screen.getByText('¿Es otra cosa?'))
    expect(screen.getByRole('listitem', { name: 'TPV antiguo' }))
      .toHaveTextContent('Le faltan las columnas «Socio» y «Tienda».')
    expect(screen.getByRole('listitem', { name: 'Exportación web' }))
      .toHaveTextContent('No puede leer el archivo: el archivo no está en la codificación «cp1252».')
  })

  it('con varios perfiles que encajan, no marca ninguno', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({ profiles: [fit('p1', 'Uno'), fit('p2', 'Dos')] })),
    })
    renderWizard(fetch)

    await chooseFile()

    expect(await screen.findByRole('radio', { name: 'Uno' })).not.toBeChecked()
    expect(screen.getByRole('radio', { name: 'Dos' })).not.toBeChecked()
    expect(screen.getByRole('button', { name: 'Importar estas ventas' })).toBeDisabled()
  })

  it('dice si ningún perfil de la empresa encaja', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({ profiles: [fit('p2', 'TPV antiguo', ['Socio'])] })),
    })
    renderWizard(fetch)

    await chooseFile()

    expect(await screen.findByRole('heading', { name: '¿De qué programa viene?' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Importar estas ventas' })).not.toBeInTheDocument()
  })

  it('solo ofrece las plantillas que la empresa aún no tiene como perfil', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({
        profiles: [fit('p1', 'Online Retail (UCI)', ['Invoice'])],
        templates: [templateFit('online_retail'), templateFit('tpv_tienda')],
      })),
    })
    renderWizard(fetch)

    await chooseFile()

    expect(await screen.findByRole('radio', { name: /TPV de tienda/ })).toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: /Online Retail/ })).not.toBeInTheDocument()
  })

  it('no ofrece los ejemplos con datos inventados si el archivo no es suyo', async () => {
    renderWizard(fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({ templates: [templateFit('tpv_tienda', ['Ticket'])] })),
    }))

    await chooseFile()

    expect(await screen.findByRole('radio', { name: 'De otro programa o de una hoja de cálculo' })).toBeInTheDocument()
    expect(screen.getAllByRole('radio')).toHaveLength(1)
  })

  it('crea un perfil desde una plantilla, vuelve a leer el archivo y lo marca si encaja', async () => {
    let profiles = [] as ReturnType<typeof fit>[]
    const fetch = fakeFetch({
      [INSPECT]: () => json(200, inspection({ profiles, templates: [templateFit('tpv_tienda')] })),
      [OVERVIEW]: () => json(200, overview()),
      'GET /profile-templates': () => json(200, templates),
      'POST /companies/c1/profiles': () => {
        profiles = [fit('p2', 'Ejemplo ficticio: TPV de tienda')]
        return json(201, profile('p2', 'Ejemplo ficticio: TPV de tienda'))
      },
    })
    renderWizard(fetch)

    await chooseFile()
    expect(await screen.findByRole('radio', { name: /TPV de tienda/ })).toBeChecked()     // la única que encaja
    await userEvent.click(screen.getByRole('button', { name: /Continuar con «.*TPV de tienda»/ }))

    expect(await screen.findByRole('heading', recognised('Ejemplo ficticio: TPV de tienda'))).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/profiles')[0].json).toEqual(templates[1].definition)
    expect(callsTo(fetch, INSPECT)).toHaveLength(2)
  })

  it('si el perfil creado no encaja con el archivo, lo dice', async () => {
    let profiles = [] as ReturnType<typeof fit>[]
    const fetch = fakeFetch({
      [INSPECT]: () => json(200, inspection({ profiles, templates: [templateFit('tpv_tienda')] })),
      [OVERVIEW]: () => json(200, overview()),
      'GET /profile-templates': () => json(200, templates),
      'POST /companies/c1/profiles': () => {
        profiles = [fit('p2', 'Ejemplo ficticio: TPV de tienda', ['Ticket'])]
        return json(201, profile('p2', 'Ejemplo ficticio: TPV de tienda'))
      },
    })
    renderWizard(fetch)

    await chooseFile()
    await userEvent.click(await screen.findByRole('button', { name: /Continuar con «.*TPV de tienda»/ }))

    // Le falta una sola: lo más probable es que sea suyo y haya cambiado, y sale sin abrir nada.
    expect(await screen.findByRole('listitem', { name: 'Ejemplo ficticio: TPV de tienda' }))
      .toHaveTextContent('Le falta la columna «Ticket».')
    expect(screen.queryByRole('button', { name: 'Importar estas ventas' })).not.toBeInTheDocument()
  })

  it('si el perfil de la plantilla se crea pero falla la lectura, al reintentar no lo crea otra vez', async () => {
    let reads = 0
    const fetch = fakeFetch({
      [INSPECT]: () => {
        reads += 1
        if (reads === 2) return json(503, { detail: 'El servidor se está reiniciando.' })
        return json(200, inspection({
          profiles: reads === 1 ? [] : [fit('p2', 'Ejemplo ficticio: TPV de tienda')],
          templates: [templateFit('tpv_tienda')],
        }))
      },
      'GET /profile-templates': () => json(200, templates),
      [OVERVIEW]: () => json(200, overview()),
      'POST /companies/c1/profiles': () => json(201, profile('p2', 'Ejemplo ficticio: TPV de tienda')),
    })
    renderWizard(fetch)
    await chooseFile()
    await userEvent.click(await screen.findByRole('button', { name: /Continuar con «.*TPV de tienda»/ }))
    expect(await screen.findByRole('alert')).toHaveTextContent('El servidor se está reiniciando.')
    expect(screen.getByText(/El perfil ya está creado/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /Continuar con «.*TPV de tienda»/ }))

    expect(await screen.findByRole('heading', recognised('Ejemplo ficticio: TPV de tienda'))).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/profiles')).toHaveLength(1)
  })

  it('muestra por qué no se pudo crear el perfil', async () => {
    const fetch = fakeFetch({
      [INSPECT]: () => json(200, inspection({ templates: [templateFit('tpv_tienda')] })),
      'GET /profile-templates': () => json(200, templates),
      'POST /companies/c1/profiles': () => json(403, { detail: 'Tu rol no permite gestionar perfiles' }),
    })
    renderWizard(fetch)

    await chooseFile()
    await userEvent.click(await screen.findByRole('button', { name: /Continuar con «.*TPV de tienda»/ }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Tu rol no permite gestionar perfiles')
  })
})

describe('quien importa sin gestionar perfiles (D48)', () => {
  it('elige entre los perfiles que hay, sin crear ni corregir ninguno', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({
        profiles: [fit('p1', 'Online Retail (UCI)'), fit('p2', 'TPV antiguo', ['Socio'])],
      })),
    })
    renderWizard(fetch, undefined, importingAnalyst)
    await chooseFile()

    expect(await screen.findByRole('heading', recognised('Online Retail (UCI)'))).toBeInTheDocument()
    await userEvent.click(screen.getByText('¿Es otra cosa?'))
    // Ve por qué no encaja el otro, pero no puede corregirlo.
    expect(screen.getByRole('listitem', { name: 'TPV antiguo' })).toHaveTextContent('Socio')
    expect(screen.queryByRole('button', { name: 'Corregir el perfil' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Cambiar sus columnas' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Decir qué es cada columna' })).not.toBeInTheDocument()
    expect(screen.queryByRole('radio')).not.toBeInTheDocument()
    expect(callsTo(fetch, 'GET /profile-templates')).toHaveLength(0)
  })

  it('si ningún perfil encaja, le dice a quién pedírselo', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({ profiles: [fit('p2', 'TPV antiguo', ['Socio'])] })),
    })
    renderWizard(fetch, undefined, importingAnalyst)
    await chooseFile()

    expect(await screen.findByRole('heading', { name: 'Este archivo aún no se puede leer' })).toBeInTheDocument()
    expect(screen.getByText(/Pide al propietario o a un administrador que lo importe/)).toBeInTheDocument()
    expect(screen.queryByRole('radio')).not.toBeInTheDocument()
  })

  it('si la empresa no tiene perfiles, también se lo dice', async () => {
    const fetch = fakeFetch({ ...withProfile, [INSPECT]: () => json(200, inspection({ profiles: [] })) })
    renderWizard(fetch, undefined, importingAnalyst)
    await chooseFile()

    expect(await screen.findByText(/Pide al propietario o a un administrador que lo importe/)).toBeInTheDocument()
  })
})

describe('importar con el perfil elegido', () => {
  it('sube el archivo con el perfil elegido y sigue la carga', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      'POST /companies/c1/imports': () => json(202, batch('queued')),
      'GET /companies/c1/imports/b1': () => json(200, batch('queued')),
    })
    renderWizard(fetch)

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
    renderWizard(fetch)

    await chooseProfileAndUpload()
    expect(await screen.findByRole('alert')).toHaveTextContent('Este archivo ya se importó')
    expect(screen.getByRole('link', { name: 'Ver la carga anterior' }))
      .toHaveAttribute('href', '/empresas/c1/datos/cargas/b0')
    await userEvent.click(screen.getByRole('button', { name: 'Importarlo de todas formas' }))

    expect(await screen.findByText(/En cola/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports')[1].form!.get('allow_duplicate_file')).toBe('true')
  })

  it('muestra el motivo si la API rechaza la subida', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      'POST /companies/c1/imports': () => json(429, { detail: 'La empresa tiene 10 importaciones sin terminar' }),
    })
    renderWizard(fetch)

    await chooseProfileAndUpload()

    expect(await screen.findByRole('alert')).toHaveTextContent('10 importaciones sin terminar')
    expect(screen.queryByRole('button', { name: 'Importarlo de todas formas' })).not.toBeInTheDocument()
  })

  it('«Importar otro archivo» llega con su perfil, que se marca si encaja', async () => {
    const fetch = fakeFetch({
      ...withProfile,
      [INSPECT]: () => json(200, inspection({ profiles: [fit('p1', 'Uno'), fit('p2', 'Dos')] })),
    })
    renderWizard(fetch, { profileId: 'p2' })

    await chooseFile()

    expect(await screen.findByRole('radio', { name: 'Dos' })).toBeChecked()
  })
})

describe('volver a empezar (entrada 47)', () => {
  it('«Importar» en el menú vuelve al primer paso aunque ya se esté en el asistente', async () => {
    const fetch = fakeFetch({ ...withProfile, 'GET /companies': () => json(200, [company]) })
    renderWithApi(<App />, fetch, { route: '/empresas/c1/datos/importar' })

    await chooseFile()
    expect(await screen.findByRole('heading', { name: /Lo reconocemos/ })).toBeInTheDocument()

    await userEvent.click(within(await pagesOf('Datos')).getByRole('link', { name: 'Importar' }))

    expect(await screen.findByLabelText('Elegir un archivo CSV o Excel')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: /Lo reconocemos/ })).not.toBeInTheDocument()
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
      'GET /companies/c1/imports/b1/overlaps': () => json(200, { lines: 0, batches: [] }),
      ...extra,
    }
  }

  it('consulta el estado hasta que la carga se procesa y muestra el resumen', async () => {
    const fetch = fakeFetch(processedRoutes([batch('queued'), batch('processing'), batch('pending_review')]))
    renderWizard(fetch)

    await chooseProfileAndUpload()

    expect(await screen.findByText(/Pendiente de revisar/)).toBeInTheDocument()
    expect(currentStep()).toHaveTextContent('Revisar y confirmar')          // siguen a la vista (F21)
    await userEvent.click(screen.getByText('Cómo se ha leído el archivo'))
    // Una fila por concepto, con su cifra al lado: cabe en cualquier ancho (entrada 47).
    const rows = screen.getByRole('table', { name: 'Filas del archivo' })
    const count = (concept: string) =>
      within(within(rows).getByRole('rowheader', { name: concept }).closest('tr')!).getByRole('cell')
    expect(count('Leídas')).toHaveTextContent('1.234')
    expect(count('Importadas')).toHaveTextContent('1.200')
    expect(count('Con advertencias (importadas)')).toHaveTextContent('15')
    expect(count('Con errores (no importadas)')).toHaveTextContent('30')
    expect(count('Descartadas: vacías')).toHaveTextContent('3')
    expect(count('Descartadas: copias con el mismo identificador de línea')).toHaveTextContent('1')
    expect(screen.getByText(/01\/12\/2010, 09:26/)).toBeInTheDocument()             // hora de Madrid
    const types = screen.getByRole('table', { name: 'Líneas por tipo' })
    expect(within(types).getByRole('row', { name: /Ventas 1.150 10.500,50\s€/ })).toBeInTheDocument()
    expect(within(types).getByRole('row', { name: /Devoluciones 50 −320,25\s€/ })).toBeInTheDocument()
  })

  it('con varias monedas, da el importe de cada una por separado (D24)', async () => {
    const mixed = batch('pending_review', { summary: summary({
      currencies: ['EUR', 'GBP'],
      amount_by_currency: { EUR: { sale: '10500.5', return: '-320.25' }, GBP: { sale: '99' } },
    }) })
    const fetch = fakeFetch(processedRoutes([mixed]))
    renderWizard(fetch)

    await chooseProfileAndUpload()

    await userEvent.click(await screen.findByText('Cómo se ha leído el archivo'))
    const types = screen.getByRole('table', { name: 'Líneas por tipo' })
    expect(within(types).getByRole('columnheader', { name: 'Importe en EUR' })).toBeInTheDocument()
    expect(within(types).getByRole('columnheader', { name: 'Importe en GBP' })).toBeInTheDocument()
    expect(within(types).getByRole('row', { name: /Ventas 1.150 10.500,50\s€ 99,00\sGBP/ })).toBeInTheDocument()
    // Sin devoluciones en GBP: no hay importe que dar, ni un cero inventado.
    expect(within(types).getByRole('row', { name: /Devoluciones 50 −320,25\s€ —/ })).toBeInTheDocument()
  })

  it('una carga antigua con varias monedas no tiene importes por tipo (T37)', async () => {
    const old = batch('pending_review', { summary: summary({ currencies: ['EUR', 'GBP'], amount_by_currency: {} }) })
    const fetch = fakeFetch(processedRoutes([old]))
    renderWizard(fetch)

    await chooseProfileAndUpload()

    await userEvent.click(await screen.findByText('Cómo se ha leído el archivo'))
    const types = screen.getByRole('table', { name: 'Líneas por tipo' })
    expect(within(types).queryByRole('columnheader', { name: /Importe/ })).not.toBeInTheDocument()
    expect(screen.getByText(/Esta carga es anterior/)).toBeInTheDocument()
  })

  it('confirma la carga', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/confirm': () => json(200, batch('confirmed')),
    }))
    renderWizard(fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Confirmar la carga' }))

    expect(await screen.findByText(/Carga confirmada/)).toBeInTheDocument()
    expect(callsTo(fetch, 'POST /companies/c1/imports/b1/confirm')).toHaveLength(1)
  })

  it('descarta la carga', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/discard': () => json(200, batch('discarded')),
    }))
    renderWizard(fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Descartar la carga' }))

    // Descartar no se puede deshacer: antes se pregunta.
    const dialog = await screen.findByRole('dialog', { name: '¿Descartar la carga?' })
    expect(dialog).toHaveTextContent('«ventas.csv» no contará en tus cifras')
    expect(callsTo(fetch, 'POST /companies/c1/imports/b1/discard')).toHaveLength(0)
    await userEvent.click(within(dialog).getByRole('button', { name: 'Descartar la carga' }))

    expect(await screen.findByText(/Carga descartada/)).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('muestra el error de la API al confirmar', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/confirm': () => json(409, { detail: 'La carga ya no está pendiente' }),
    }))
    renderWizard(fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Confirmar la carga' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('La carga ya no está pendiente')
  })

  it('explica por qué falló y permite descartarla', async () => {
    const failed = batch('failed', { failure_reason: 'El archivo no tiene ninguna fila válida' })
    const fetch = fakeFetch(processedRoutes([failed]))
    renderWizard(fetch)

    await chooseProfileAndUpload()

    expect(await screen.findByText(/El archivo no tiene ninguna fila válida/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Descartar la carga' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirmar la carga' })).not.toBeInTheDocument()
  })

  it('después de terminar, permite importar otro archivo con el mismo perfil ya elegido', async () => {
    const fetch = fakeFetch(processedRoutes([batch('pending_review')], {
      'POST /companies/c1/imports/b1/confirm': () => json(200, batch('confirmed')),
    }))
    renderWizard(fetch)

    await chooseProfileAndUpload()
    await userEvent.click(await screen.findByRole('button', { name: 'Confirmar la carga' }))
    await userEvent.click(await screen.findByRole('link', { name: 'Importar otro archivo' }))
    await chooseFile()

    expect(await screen.findByRole('heading', recognised('Online Retail (UCI)'))).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Importar estas ventas' })).toBeEnabled()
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
    renderWizard(fetch)

    await chooseProfileAndUpload()

    const issues = await screen.findByRole('table', { name: 'Incidencias' })
    expect(await within(issues).findByRole('row', { name: /Error 4 Fecha Fecha vacía/ })).toBeInTheDocument()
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
        ? json(200, { total: 1, items: [issue(7, 'país no reconocido', 'warning')], next_cursor: null })
        : json(200, { total: 1, items: [issue(4, 'Fecha vacía')], next_cursor: null })),
    })
    renderWizard(fetch)

    await chooseProfileAndUpload()
    await screen.findByText('Fecha vacía')
    await userEvent.selectOptions(screen.getByLabelText('Nivel'), 'warning')

    expect(await screen.findByText('País no reconocido')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Fecha vacía')).not.toBeInTheDocument())
  })
})
