/**
 * Asistente de importación, tarea 5: crear un perfil nuevo para el archivo, con sus
 * columnas, formatos y reglas (D38, D41, D42), probarlo y guardarlo.
 */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router'
import type { Inspection, Preview } from '../../api/types'
import type { Call, FakeFetch } from '../../test/fakeApi'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company, fit, inspection, overview, template } from '../../test/fixtures'
import { refocusWindow, settled } from '../../test/focus'
import { renderWithApi } from '../../test/render'
import { ImportWizard } from './ImportWizard'
import { classificationRules } from './newProfile'

const INSPECT = 'POST /companies/c1/imports/inspect'
const PREVIEW = 'POST /companies/c1/imports/preview'
const CREATE = 'POST /companies/c1/profiles'

const preview: Preview = {
  lines: [{
    source_row_number: 2, transaction_date: '2025-01-01T09:00:00Z', line_type: 'sale', amount: '10.00',
    currency: 'EUR', external_line_id: null, document_id: 'P1', customer_ref: 'Ana', product_ref: 'A1',
    product_name: 'Taza', product_category: null, quantity: '1', unit_price: '10', country_code: null,
    country_label: null, region: null,
    status: 'completed', status_label: 'Pagado', discount_amount: null, tax_amount: null,
    cost_amount: null, store: null, channel: null, seller: null, supplier: null, brand: null, payment_method: null,
    tax_rate: null, customer_email: null, customer_name: null,
  }],
  issues: [{ level: 'error', code: 'invalid_value', message: 'fecha no válida: «32/01/2025»', row: 3,
             field: 'transaction_date' },
           { level: 'warning', code: 'other_line_type', message: 'se importa en «Otras», que no cuentan en las ventas (Pendiente)',
             row: 4, field: 'line_type' }],
  summary: { rows_read: 2, rows_imported: 1, rows_with_errors: 1, rows_with_warnings: 0, rows_discarded: 0,
             line_type_counts: { sale: 1 }, currencies: ['EUR'] },
  complete: true,
} as unknown as Preview

type Format = Inspection['column_formats'][string]
const plain = (found: Partial<Format> = {}): Format => ({ numeric: false, decimal: null, ambiguous: false, dates: [], ...found })

let created = false

function routes(extra = {}) {
  created = false
  return {
    [INSPECT]: () => json(200, inspection({
      reading: { encoding: 'cp1252', csv_delimiter: ';', skip_rows: 0, sheet_name: null },
      columns: ['Fecha', 'Total', 'Estado', 'Cliente'],
      sample_rows: [['01/01/2025', '10,00', 'Pagado', 'Ana'], ['32/01/2025', '−5,00', 'Devuelto', 'Luis']],
      distinct_values: { Estado: ['Devuelto', 'Pagado'] },
      suggestions: { transaction_date: 'Fecha', amount: 'Total', status: 'Estado', customer_ref: 'Cliente' },
      profiles: created ? [fit('p9', 'Tienda online')] : [],
      column_formats: {
        Fecha: plain({ dates: ['%d/%m/%Y'] }), Total: plain({ numeric: true, decimal: ',' }),
        Estado: plain(), Cliente: plain(),
      },
    })),
    'GET /profile-templates': () => json(200, [template('tpv_tienda', 'Ejemplo ficticio: TPV de tienda')]),
    'POST /companies/c1/imports/overview': () => json(200, overview()),
    [PREVIEW]: () => json(200, preview),
    [CREATE]: (call: Call) => {
      created = true
      return json(201, { id: 'p9', name: 'Tienda online', definition: call.json })
    },
    ...extra,
  }
}

function renderWizard(fetch: FakeFetch) {
  return renderWithApi(
    <Routes>
      <Route path="/empresas/:companyId/datos/importar" element={<ImportWizard company={company} />} />
    </Routes>,
    fetch, { route: '/empresas/c1/datos/importar' })
}

async function openEditor() {
  const file = new File(['Fecha;Total;Estado;Cliente\n'], 'ventas.csv', { type: 'text/csv' })
  await userEvent.upload(await screen.findByLabelText('Elegir un archivo CSV o Excel'), file)
  await userEvent.click(await screen.findByRole('radio', { name: /De otro programa/ }))
  await userEvent.click(screen.getByRole('button', { name: 'Decir qué es cada columna' }))
  await screen.findByRole('heading', { name: '¿Qué es cada columna?' })
  await screen.findByRole('combobox', { name: 'Fecha' })
  await userEvent.click(screen.getByText('Cómo se lee el archivo'))
}

const column = (name: string) => screen.getByRole('combobox', { name })
const nameField = () => screen.getByRole('textbox', { name: /Un nombre/ })

/** Una columna que ya vale para un dato, también para otro. */
async function alsoUse(name: string, field: string) {
  await userEvent.click(screen.getByText('¿Una columna vale para dos datos?'))
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'La columna' }), name)
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'es también' }), field)
  await userEvent.click(screen.getByRole('button', { name: 'Añadir' }))
}

/** Lo mínimo para poder probarlo: nombre, moneda, estados y devoluciones. */
async function fillIn() {
  await userEvent.clear(nameField())
  await userEvent.type(nameField(), 'Tienda online')
  await userEvent.type(screen.getByRole('textbox', { name: /Moneda de las líneas/ }), 'eur')
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Estado «Pagado»' }), 'completed')
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Estado «Devuelto»' }), 'returned')
  await userEvent.click(screen.getByRole('radio', { name: /Con un estado/ }))
}

const tryIt = () => screen.getByRole('button', { name: 'Probar con el archivo' })
const save = () => screen.getByRole('button', { name: 'Guardar y seguir' })
const sentProfile = (fetch: FakeFetch, route: string, index = 0) =>
  JSON.parse(callsTo(fetch, route)[index].form!.get('profile') as string)

describe('crear un perfil nuevo', () => {
  it('parte de la lectura detectada y de todas las sugerencias, marcadas', async () => {
    renderWizard(fakeFetch(routes()))
    await openEditor()

    expect(screen.getByRole('combobox', { name: 'Codificación' })).toHaveValue('cp1252')
    expect(screen.getByRole('combobox', { name: 'Separador' })).toHaveValue(';')
    // Una fila por columna del archivo, en su orden, y no una por cada dato que existe.
    const rows = within(screen.getByRole('table', { name: 'Columnas del archivo' })).getAllByRole('rowheader')
    expect(rows.map((row) => row.textContent)).toEqual(['Fecha', 'Total', 'Estado', 'Cliente'])
    expect(column('Fecha')).toHaveValue('transaction_date')
    expect(column('Total')).toHaveValue('amount')
    expect(screen.getByRole('row', { name: /^Fecha/ })).toHaveTextContent('Sugerida')
    expect(screen.getByRole('row', { name: /^Fecha/ })).toHaveTextContent('01/01/2025 · 32/01/2025')
    expect(screen.getByRole('textbox', { name: 'Zona horaria de las fechas' })).toHaveValue('Europe/Madrid')
  })

  it('no elige de entrada cómo vienen las devoluciones (D38) y dice qué falta', async () => {
    renderWizard(fakeFetch(routes()))
    await openEditor()
    await userEvent.clear(nameField())

    for (const radio of within(screen.getByRole('group', { name: /devoluciones/ })).getAllByRole('radio')) {
      expect(radio).not.toBeChecked()
    }
    expect(tryIt()).toBeDisabled()
    const missing = screen.getByRole('list', { name: 'Falta para probarlo' })
    expect(missing).toHaveTextContent('Ponle un nombre')
    expect(missing).toHaveTextContent('Elige cómo indica el archivo las devoluciones.')
    expect(missing).toHaveTextContent('Indica qué significa el estado «Pagado».')
  })

  it('lo prueba con el archivo y enseña cómo quedarían las primeras filas', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()
    await fillIn()

    await userEvent.click(tryIt())

    const result = await screen.findByRole('region', { name: 'Prueba con el archivo' })
    expect(result).toHaveTextContent('De las primeras 2 filas: 1 importada, 1 con errores, 0 con advertencias')
    expect(within(result).getByRole('row', { name: /Taza/ })).toHaveTextContent('Ventas')
    expect(result).toHaveTextContent('Fila 3 · Fecha: Fecha no válida: «32/01/2025».')
    expect(result).toHaveTextContent('Fila 4 · Tipo de línea: Se importa en «Otras», que no cuentan en las ventas (Pendiente).')
    const sent = sentProfile(fetch, PREVIEW)
    expect(sent).toMatchObject({
      name: 'Tienda online', currency: 'EUR', encoding: 'cp1252', csv_delimiter: ';', skip_rows: 0,
      columns: { transaction_date: 'Fecha', amount: 'Total', status: 'Estado', customer_ref: 'Cliente' },
      status_values: { Pagado: 'completed', Devuelto: 'returned' },
    })
    expect(sent.classification_rules).toEqual(classificationRules(true, 'status'))
    expect((callsTo(fetch, PREVIEW)[0].form!.get('file') as File).name).toBe('ventas.csv')
  })

  it('pregunta cómo viene el coste solo si se asigna su columna, y lo enseña en la prueba (D79)', async () => {
    const withCost = { ...preview, lines: [{ ...preview.lines[0], cost_amount: '4.00' }] }
    const fetch = fakeFetch(routes({ [PREVIEW]: () => json(200, withCost) }))
    renderWizard(fetch)
    await openEditor()
    await fillIn()
    expect(screen.queryByRole('group', { name: /El coste es/ })).not.toBeInTheDocument()

    await alsoUse('Total', 'cost_amount')

    const question = screen.getByRole('group', { name: '¿El coste es de una unidad o de toda la línea?' })
    for (const radio of within(question).getAllByRole('radio')) expect(radio).not.toBeChecked()
    expect(tryIt()).toBeDisabled()
    await userEvent.click(within(question).getByRole('radio', { name: /De una unidad/ }))
    await userEvent.click(tryIt())

    const result = await screen.findByRole('region', { name: 'Prueba con el archivo' })
    expect(within(result).getByRole('columnheader', { name: 'Coste' })).toBeInTheDocument()
    expect(within(result).getByRole('row', { name: /Taza/ })).toHaveTextContent('4,00')
    expect(sentProfile(fetch, PREVIEW)).toMatchObject({ cost_basis: 'unit', columns: { cost_amount: 'Total' } })
  })

  it('enseña en la prueba la tienda, el canal y el vendedor solo si el archivo los trae (D80)', async () => {
    const line = { ...preview.lines[0], store: 'Centro', seller: 'Eva' }
    const fetch = fakeFetch(routes({ [PREVIEW]: () => json(200, { ...preview, lines: [line] }) }))
    renderWizard(fetch)
    await openEditor()
    await fillIn()
    await alsoUse('Cliente', 'store')
    await alsoUse('Cliente', 'seller')

    await userEvent.click(tryIt())

    const result = await screen.findByRole('region', { name: 'Prueba con el archivo' })
    const headers = within(result).getAllByRole('columnheader').map((h) => h.textContent)
    expect(headers).toContain('Tienda')
    expect(headers).toContain('Vendedor')
    expect(headers).not.toContain('Canal')
    expect(within(result).getByRole('row', { name: /Centro.*Eva/ })).toBeInTheDocument()
    expect(sentProfile(fetch, PREVIEW)).toMatchObject({ columns: { store: 'Cliente', seller: 'Cliente' } })
  })

  it('solo se guarda lo que se ha probado tal cual', async () => {
    renderWizard(fakeFetch(routes()))
    await openEditor()
    await fillIn()
    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }))
    expect(save()).toBeDisabled()

    await userEvent.click(tryIt())
    await screen.findByRole('region', { name: 'Prueba con el archivo' })
    expect(save()).toBeEnabled()

    await userEvent.click(screen.getByRole('checkbox', { name: /mayúsculas/ }))
    expect(save()).toBeDisabled()
    expect(screen.getByText('Has cambiado algo después de probarlo: vuelve a probarlo.')).toBeInTheDocument()
  })

  it('lo guarda tal como lo probó y lo marca para importar', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()
    await fillIn()
    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }))
    await userEvent.click(tryIt())
    await screen.findByRole('region', { name: 'Prueba con el archivo' })

    await userEvent.click(save())

    expect(await screen.findByRole('heading', { name: 'Lo reconocemos: «Tienda online»' })).toBeInTheDocument()
    expect(callsTo(fetch, CREATE)[0].json).toEqual(sentProfile(fetch, PREVIEW))
  })

  describe('si el perfil se guarda pero falla volver a leer el archivo', () => {
    const UPDATE = 'PUT /companies/c1/profiles/p9'
    const read = routes()[INSPECT]

    /** Hasta el primer «Guardar», que crea el perfil y se queda sin la lectura. */
    async function saveWithoutReading() {
      let cut = true
      const fetch = fakeFetch(routes({
        [INSPECT]: () => {
          if (!created || !cut) return read()
          cut = false
          return json(503, { detail: 'El servidor se está reiniciando.' })
        },
        [UPDATE]: (call: Call) => json(200, { id: 'p9', name: 'Tienda online', definition: call.json }),
      }))
      renderWizard(fetch)
      await openEditor()
      await fillIn()
      await userEvent.click(screen.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }))
      await userEvent.click(tryIt())
      await screen.findByRole('region', { name: 'Prueba con el archivo' })
      await userEvent.click(save())
      expect(await screen.findByRole('alert')).toHaveTextContent('El servidor se está reiniciando.')
      expect(screen.getByText(/Ya está guardado/)).toBeInTheDocument()
      return fetch
    }

    it('al reintentar solo se repite la lectura', async () => {
      const fetch = await saveWithoutReading()

      await userEvent.click(save())

      expect(await screen.findByRole('heading', { name: 'Lo reconocemos: «Tienda online»' })).toBeInTheDocument()
      expect(callsTo(fetch, CREATE)).toHaveLength(1)
      expect(callsTo(fetch, UPDATE)).toHaveLength(0)
    })

    it('si antes de reintentar se cambia, se guarda el cambio en el mismo perfil', async () => {
      const fetch = await saveWithoutReading()

      await userEvent.click(screen.getByRole('checkbox', { name: /mayúsculas/ }))
      await userEvent.click(tryIt())
      await waitFor(() => expect(save()).toBeEnabled())
      await userEvent.click(save())

      expect(await screen.findByRole('heading', { name: 'Lo reconocemos: «Tienda online»' })).toBeInTheDocument()
      expect(callsTo(fetch, CREATE)).toHaveLength(1)
      expect(callsTo(fetch, UPDATE)[0].json).toEqual(sentProfile(fetch, PREVIEW, 1))
    })
  })

  it('volver a la ventana no sube otra vez el archivo', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()
    const uploads = callsTo(fetch, INSPECT).length

    refocusWindow()
    await settled()

    expect(callsTo(fetch, INSPECT)).toHaveLength(uploads)
  })

  it('muestra por qué la API no lo puede probar', async () => {
    renderWizard(fakeFetch(routes({
      [PREVIEW]: () => json(422, { detail: [{ msg: 'Zona horaria desconocida: Madrid.' }] }),
    })))
    await openEditor()
    await fillIn()

    await userEvent.click(tryIt())

    expect(await screen.findByRole('alert')).toHaveTextContent('Zona horaria desconocida: Madrid.')
    expect(save()).toBeDisabled()
  })

  it('muestra por qué la API no lo guardó', async () => {
    renderWizard(fakeFetch(routes({
      [CREATE]: () => json(409, { detail: 'Ya hay un perfil llamado «Tienda online»' }),
    })))
    await openEditor()
    await fillIn()
    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado/ }))
    await userEvent.click(tryIt())
    await screen.findByRole('region', { name: 'Prueba con el archivo' })

    await userEvent.click(save())

    expect(await screen.findByRole('alert')).toHaveTextContent('Ya hay un perfil llamado «Tienda online»')
  })

  it('pide el tipo de impuesto si los importes lo incluyen y el archivo no lo trae', async () => {
    renderWizard(fakeFetch(routes()))
    await openEditor()
    await fillIn()

    await userEvent.click(screen.getByRole('radio', { name: /Sí, incluyen impuestos/ }))
    expect(screen.getByRole('list', { name: 'Falta para probarlo' }))
      .toHaveTextContent('Indica el tipo de impuesto: el archivo no tiene columna de impuesto.')
    await userEvent.type(screen.getByRole('textbox', { name: 'Tipo de impuesto predeterminado (%)' }), '21')

    expect(screen.queryByRole('list', { name: 'Falta para probarlo' })).not.toBeInTheDocument()
    expect(tryIt()).toBeEnabled()
  })

  it('«Volver» no crea nada', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()

    await userEvent.click(screen.getByRole('button', { name: 'Volver' }))

    expect(await screen.findByRole('heading', { name: '¿De qué programa viene?' })).toBeInTheDocument()
    expect(callsTo(fetch, CREATE)).toHaveLength(0)
  })
})

describe('los decimales y las fechas se deducen (D133)', () => {
  const formats = (Fecha: Partial<Format>, Total: Partial<Format>) => {
    const base = routes()
    return { ...base, [INSPECT]: async () => {
      const found = await base[INSPECT]().json() as Inspection
      return json(200, { ...found, column_formats: { ...found.column_formats, Fecha: plain(Fecha), Total: plain({ numeric: true, ...Total }) } })
    } } as unknown as ReturnType<typeof routes>
  }

  it('dice lo que ha entendido, con un ejemplo, y lo envía al probarlo', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()

    expect(screen.getByText(/Las fechas se leen como día\/mes\/año, por ejemplo «01\/01\/2025»/)).toBeInTheDocument()
    expect(screen.getByText(/Los decimales van con coma, por ejemplo «10,00»/)).toBeInTheDocument()

    await fillIn()
    await userEvent.click(tryIt())
    await screen.findByRole('region', { name: 'Prueba con el archivo' })
    expect(sentProfile(fetch, PREVIEW))
      .toMatchObject({ decimal_separator: ',', thousands_separator: '.', date_format: '%d/%m/%Y' })
  })

  it('si no se puede saber, lo pregunta y no deja probar sin contestar', async () => {
    const fetch = fakeFetch(formats({ dates: ['%d/%m/%Y', '%m/%d/%Y'] }, { ambiguous: true }))
    renderWizard(fetch)
    await openEditor()
    await fillIn()

    const missing = screen.getByRole('list', { name: 'Falta para probarlo' })
    expect(missing).toHaveTextContent('Indica cómo se escriben los decimales.')
    expect(missing).toHaveTextContent('Indica cómo se escriben las fechas.')
    expect(tryIt()).toBeDisabled()

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Cómo se escriben los decimales' }), '.')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Cómo se escriben las fechas' }), '%m/%d/%Y')
    await userEvent.click(tryIt())
    await screen.findByRole('region', { name: 'Prueba con el archivo' })
    expect(sentProfile(fetch, PREVIEW))
      .toMatchObject({ decimal_separator: '.', thousands_separator: ',', date_format: '%m/%d/%Y' })
  })

  it('una columna que no se usa no se envía', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()
    await fillIn()

    await userEvent.selectOptions(column('Cliente'), 'No se usa')
    await userEvent.click(tryIt())
    await screen.findByRole('region', { name: 'Prueba con el archivo' })
    expect(sentProfile(fetch, PREVIEW).columns).toEqual({ transaction_date: 'Fecha', amount: 'Total', status: 'Estado' })
  })
})

describe('opciones avanzadas (D64)', () => {
  it('se envían con el perfil al probarlo', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()
    await fillIn()
    await userEvent.click(screen.getByText(/^Opciones avanzadas/))
    await userEvent.type(screen.getByRole('textbox', { name: 'Envíos' }), 'ENVIO')
    expect(screen.getByRole('list', { name: 'Falta para probarlo' }))
      .toHaveTextContent('asigna la columna de referencia del producto')

    await alsoUse('Cliente', 'product_ref')
    await userEvent.click(screen.getByRole('checkbox', { name: 'Fecha' }))
    await userEvent.click(tryIt())

    await screen.findByRole('region', { name: 'Prueba con el archivo' })
    const sent = sentProfile(fetch, PREVIEW)
    expect(sent.duplicate_key).toEqual(['transaction_date'])
    expect(sent.classification_rules).toContainEqual(
      { line_type: 'shipping', description: 'Envío, según su referencia', product_refs: ['ENVIO'] })
  })
})
