/**
 * Asistente de importación, tarea 4: corregir un perfil que no encaja con el archivo
 * (D40). Se ajusta cómo leer el archivo y qué columna es cada campo, con las
 * sugerencias de D39 marcadas, y se guarda el perfil.
 */

import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { Route, Routes } from 'react-router'
import type { Call, FakeFetch } from '../../test/fakeApi'
import { callsTo, fakeFetch, json } from '../../test/fakeApi'
import { company, fit, inspection, overview, template } from '../../test/fixtures'
import { renderWithApi } from '../../test/render'
import { ImportWizard } from './ImportWizard'
import { classificationRules } from './newProfile'

const INSPECT = 'POST /companies/c1/imports/inspect'
const PROFILE = '/companies/c1/profiles/p2'

/** Un perfil con reglas, que la corrección no debe tocar. */
const definition = {
  name: 'TPV antiguo',
  columns: { transaction_date: 'Fecha', amount: 'Importe', customer_ref: 'Socio' },
  encoding: 'utf-8', csv_delimiter: ',', skip_rows: 0, sheet_name: null,
  timezone: 'Europe/Madrid', currency: 'EUR',
  classification_rules: [{ line_type: 'sale', description: 'Todo es venta' }],
}

/** El archivo, leído con «,» o con «;»: cambian sus columnas. */
function readBody(call: Call) {
  const semicolon = call.form!.get('csv_delimiter') === ';'
  const columns = semicolon ? ['Día', 'Total'] : ['Fecha', 'Importe', 'Cliente nuevo']
  return inspection({
    reading: { encoding: 'utf-8', csv_delimiter: semicolon ? ';' : ',', skip_rows: 0, sheet_name: null },
    columns,
    sample_rows: semicolon
      ? [['01/01/2025', '10'], ['02/01/2025', '12']]
      : [['2025-01-01', '10', 'Ana'], ['2025-01-02', '12', 'Luis']],
    profiles: [fit('p2', 'TPV antiguo', fixed ? [] : ['Socio'])],
    suggestions: semicolon ? {} : { transaction_date: 'Fecha', amount: 'Importe', customer_ref: 'Cliente nuevo' },
  })
}
let fixed = false
const read = (call: Call) => json(200, readBody(call))

function routes(extra = {}) {
  fixed = false
  return {
    [INSPECT]: read,
    'GET /profile-templates': () => json(200, [template('tpv_tienda', 'Ejemplo ficticio: TPV de tienda')]),
    'POST /companies/c1/imports/overview': () => json(200, overview()),
    [`GET ${PROFILE}`]: () => json(200, { id: 'p2', name: 'TPV antiguo', definition }),
    [`PUT ${PROFILE}`]: (call: Call) => {
      fixed = true
      return json(200, { id: 'p2', name: 'TPV antiguo', definition: call.json })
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
  const file = new File(['Fecha,Importe,Cliente nuevo\n'], 'ventas.csv', { type: 'text/csv' })
  await userEvent.upload(await screen.findByLabelText('Elegir un archivo CSV o Excel'), file)
  const misfit = await screen.findByRole('listitem', { name: 'TPV antiguo' })
  await userEvent.click(within(misfit).getByRole('button', { name: 'Corregir el perfil' }))
  await screen.findByRole('heading', { name: 'Corregir el perfil «TPV antiguo»' })
  // Espera a que el editor tenga el perfil y el archivo leído con sus opciones.
  await screen.findByRole('table', { name: 'Columnas del archivo' })
}

/** El desplegable de una columna del archivo: qué dato es. */
const column = (name: string) => screen.getByRole('combobox', { name })
const recognised = { name: 'Lo reconocemos: «TPV antiguo»' }

/** Una columna que ya vale para un dato, también para otro. */
async function alsoUse(name: string, field: string) {
  await userEvent.click(screen.getByText('¿Una columna vale para dos datos?'))
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'La columna' }), name)
  await userEvent.selectOptions(screen.getByRole('combobox', { name: 'es también' }), field)
  await userEvent.click(screen.getByRole('button', { name: 'Añadir' }))
}

describe('corregir un perfil que no encaja (D40)', () => {
  it('parte de las columnas del perfil y sugiere la que falta, marcada como sugerida', async () => {
    renderWizard(fakeFetch(routes()))

    await openEditor()

    expect(column('Fecha')).toHaveValue('transaction_date')
    expect(column('Importe')).toHaveValue('amount')
    expect(column('Cliente nuevo')).toHaveValue('customer_ref')
    const client = screen.getByRole('row', { name: /^Cliente/ })
    expect(client).toHaveTextContent('Sugerida')
    expect(client).toHaveTextContent('El perfil usaba «Socio», que no está en este archivo.')
    expect(client).toHaveTextContent('Ana · Luis')
    expect(screen.getByRole('row', { name: /^Fecha/ })).not.toHaveTextContent('Sugerida')
  })

  it('no guarda hasta que se revisan las sugerencias', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()

    const save = screen.getByRole('button', { name: 'Guardar el perfil' })
    expect(save).toBeDisabled()
    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }))
    expect(save).toBeEnabled()
  })

  it('cambiar una sugerencia a mano también la da por revisada', async () => {
    renderWizard(fakeFetch(routes()))
    await openEditor()

    await userEvent.selectOptions(column('Cliente nuevo'), 'Vendedor')

    expect(screen.getByRole('row', { name: /^Cliente/ })).not.toHaveTextContent('Sugerida')
    expect(screen.queryByRole('checkbox', { name: /He revisado/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar el perfil' })).toBeEnabled()
  })

  it('guarda las columnas y la lectura sin tocar el resto, y el perfil queda marcado', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()

    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar el perfil' }))

    expect(await screen.findByRole('heading', recognised)).toBeInTheDocument()
    expect(callsTo(fetch, `PUT ${PROFILE}`)[0].json).toEqual({
      ...definition,
      columns: { transaction_date: 'Fecha', amount: 'Importe', customer_ref: 'Cliente nuevo' },
    })
  })

  it('al añadir el coste a un perfil, pregunta si es por unidad o por línea (D79)', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()
    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado las columnas sugeridas/ }))

    await alsoUse('Importe', 'cost_amount')

    expect(screen.getByText('Indica si el coste es de una unidad o de toda la línea.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar el perfil' })).toBeDisabled()
    await userEvent.click(screen.getByRole('radio', { name: 'De toda la línea' }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar el perfil' }))

    await waitFor(() => expect(callsTo(fetch, `PUT ${PROFILE}`)).toHaveLength(1))
    expect(callsTo(fetch, `PUT ${PROFILE}`)[0].json).toMatchObject({
      cost_basis: 'line', columns: { cost_amount: 'Importe' } })
  })

  it('una columna sin asignar deja de estar en el perfil', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()

    await userEvent.selectOptions(column('Cliente nuevo'), 'No se usa')
    await userEvent.click(screen.getByRole('button', { name: 'Guardar el perfil' }))

    await screen.findByRole('heading', recognised)
    expect((callsTo(fetch, `PUT ${PROFILE}`)[0].json as typeof definition).columns)
      .toEqual({ transaction_date: 'Fecha', amount: 'Importe' })
  })

  it('pide la fecha y el importe, o la cantidad y el precio', async () => {
    renderWizard(fakeFetch(routes()))
    await openEditor()

    await userEvent.selectOptions(column('Fecha'), '')
    await userEvent.selectOptions(column('Importe'), '')

    expect(screen.getByText('Falta la columna de la fecha.')).toBeInTheDocument()
    expect(screen.getByText('Falta la columna del importe, o las de cantidad y precio unitario.'))
      .toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar el perfil' })).toBeDisabled()

    await userEvent.selectOptions(column('Importe'), 'Cantidad')
    await userEvent.selectOptions(column('Cliente nuevo'), 'Precio unitario')
    expect(screen.queryByText(/Falta la columna del importe/)).not.toBeInTheDocument()
  })

  it('al cambiar el separador vuelve a leer el archivo y avisa de las columnas que ya no están', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()

    await userEvent.click(screen.getByText('Cómo se lee el archivo'))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Separador' }), ';')

    expect(await screen.findByText('Fecha: la columna «Fecha» no está en este archivo.')).toBeInTheDocument()
    const last = callsTo(fetch, INSPECT).at(-1)!.form!
    expect(last.get('csv_delimiter')).toBe(';')
    expect(last.get('encoding')).toBe('utf-8')
    expect(last.get('skip_rows')).toBe('0')
    expect(within(column('Día')).getByRole('option', { name: 'Fecha' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar el perfil' })).toBeDisabled()

    // Con fecha e importe, aún falta decidir qué pasa con el cliente sugerido, que ya no está.
    await userEvent.selectOptions(column('Día'), 'Fecha')
    await userEvent.selectOptions(column('Total'), 'Importe de la línea')
    expect(screen.getByText('Cliente: la columna «Cliente nuevo» no está en este archivo.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Guardar el perfil' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Quitar Cliente' }))
    expect(screen.getByRole('button', { name: 'Guardar el perfil' })).toBeEnabled()
  })

  it('en un Excel elige la hoja y la guarda en el perfil', async () => {
    const excel = (call: Call) => {
      const sheet = (call.form!.get('sheet_name') as string | null) ?? 'Resumen'
      return json(200, inspection({
        format: 'xlsx', sheets: ['Resumen', 'Ventas'],
        reading: { encoding: null, csv_delimiter: null, skip_rows: 0, sheet_name: sheet },
        columns: sheet === 'Ventas' ? ['Fecha', 'Importe', 'Socio'] : ['Mes', 'Total'],
        sample_rows: [],
        profiles: [fit('p2', 'TPV antiguo', fixed ? [] : ['Fecha', 'Importe', 'Socio'])],
        suggestions: {},
      }))
    }
    const fetch = fakeFetch(routes({ [INSPECT]: excel }))
    renderWizard(fetch)
    await openEditor()

    await userEvent.click(screen.getByText('Cómo se lee el archivo'))
    expect(screen.queryByRole('combobox', { name: 'Separador' })).not.toBeInTheDocument()
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Hoja' }), 'Ventas')
    await waitFor(() => expect(column('Socio')).toHaveValue('customer_ref'))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar el perfil' }))

    await screen.findByRole('heading', recognised)
    const saved = callsTo(fetch, `PUT ${PROFILE}`)[0].json as Record<string, unknown>
    expect(saved.sheet_name).toBe('Ventas')
    expect(callsTo(fetch, INSPECT).at(-2)!.form!.get('sheet_name')).toBe('Ventas')
  })

  it('si el perfil no podía leer el archivo, parte de la lectura detectada', async () => {
    const fetch = fakeFetch(routes({
      [INSPECT]: (call: Call) => {
        const response = readBody(call)
        response.profiles = [fit('p2', 'TPV antiguo', [], 'el archivo no está en la codificación «cp1252»')]
        return json(200, response)
      },
      [`GET ${PROFILE}`]: () => json(200, { id: 'p2', name: 'TPV antiguo',
                                            definition: { ...definition, encoding: 'cp1252' } }),
    }))
    renderWizard(fetch)
    await openEditor()

    await userEvent.click(screen.getByText('Cómo se lee el archivo'))
    expect(screen.getByRole('combobox', { name: 'Codificación' })).toHaveValue('utf-8')
  })

  it('muestra por qué la API no guardó el perfil', async () => {
    renderWizard(fakeFetch(routes({
      [`PUT ${PROFILE}`]: () => json(422, { detail: [{ msg: 'Zona horaria desconocida: Madrid.' }] }),
    })))
    await openEditor()

    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar el perfil' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Zona horaria desconocida: Madrid.')
  })

  it('se puede probar antes de guardar, con el perfil tal como quedaría', async () => {
    const fetch = fakeFetch(routes({
      'POST /companies/c1/imports/preview': () => json(200, {
        lines: [], issues: [],
        summary: { rows_read: 2, rows_imported: 2, rows_with_errors: 0, rows_with_warnings: 0,
                   rows_discarded: 0, line_type_counts: { sale: 2 }, currencies: ['EUR'] },
        complete: true,
      }),
    }))
    renderWizard(fetch)
    await openEditor()

    await userEvent.click(screen.getByRole('button', { name: 'Probar con el archivo' }))

    expect(await screen.findByRole('region', { name: 'Prueba con el archivo' }))
      .toHaveTextContent('De las primeras 2 filas: 2 importadas, 0 con errores, 0 con advertencias.')
    const sent = JSON.parse(callsTo(fetch, 'POST /companies/c1/imports/preview')[0].form!.get('profile') as string)
    expect(sent).toEqual({
      ...definition,
      columns: { transaction_date: 'Fecha', amount: 'Importe', customer_ref: 'Cliente nuevo' },
    })
  })

  it('«Volver» no guarda nada', async () => {
    const fetch = fakeFetch(routes())
    renderWizard(fetch)
    await openEditor()

    await userEvent.click(screen.getByRole('button', { name: 'Volver' }))

    expect(await screen.findByRole('listitem', { name: 'TPV antiguo' })).toBeInTheDocument()
    expect(callsTo(fetch, `PUT ${PROFILE}`)).toHaveLength(0)
  })
})

describe('añadir columnas a un perfil que ya encaja (D57)', () => {
  it('se abre desde el perfil elegido y guarda también la columna nueva', async () => {
    const base = routes()
    const withCategory = (call: Call) => json(200, inspection({
      ...readBody(call), columns: ['Fecha', 'Importe', 'Socio', 'Familia'],
      sample_rows: [['2025-01-01', '10', 'Ana', 'Hogar']], profiles: [fit('p2', 'TPV antiguo')],
      suggestions: {} }))
    const fetch = fakeFetch({ ...base, [INSPECT]: withCategory })
    renderWizard(fetch)
    const file = new File(['Fecha,Importe,Socio,Familia\n'], 'ventas.csv', { type: 'text/csv' })
    await userEvent.upload(await screen.findByLabelText('Elegir un archivo CSV o Excel'), file)

    await userEvent.click(await screen.findByRole('button', { name: 'Cambiar sus columnas' }))
    await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Familia' }), 'Categoría del producto')
    await userEvent.click(screen.getByRole('button', { name: /^Guardar/ }))

    await waitFor(() => expect(callsTo(fetch, `PUT ${PROFILE}`)).toHaveLength(1))
    expect(callsTo(fetch, `PUT ${PROFILE}`)[0].json).toEqual({
      ...definition, columns: { ...definition.columns, product_category: 'Familia' } })
  })
})

describe('opciones avanzadas de un perfil ya creado (D70)', () => {
  const openAdvanced = () => userEvent.click(screen.getByText(/^Opciones avanzadas/))

  it('en un perfil del asistente cambia las referencias y rehace sus reglas', async () => {
    const own = { ...definition, columns: { ...definition.columns, product_ref: 'Cliente nuevo' },
                  classification_rules: classificationRules(false, 'negative') }
    const fetch = fakeFetch(routes({
      [`GET ${PROFILE}`]: () => json(200, { id: 'p2', name: 'TPV antiguo', definition: own }) }))
    renderWizard(fetch)
    await openEditor()
    await openAdvanced()

    await userEvent.type(screen.getByLabelText('Envíos'), 'POST')
    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar el perfil' }))

    await waitFor(() => expect(callsTo(fetch, `PUT ${PROFILE}`)).toHaveLength(1))
    const saved = callsTo(fetch, `PUT ${PROFILE}`)[0].json as typeof definition
    expect(saved.classification_rules[0]).toMatchObject({ line_type: 'shipping', product_refs: ['POST'] })
  })

  it('en uno con otras reglas las enseña sin dejar cambiarlas, y sí deja cambiar los duplicados', async () => {
    const rules = [{ line_type: 'shipping', description: 'Transporte', product_refs: ['DOT', 'POST'] },
                   ...definition.classification_rules]
    const fetch = fakeFetch(routes({ [`GET ${PROFILE}`]: () => json(200, {
      id: 'p2', name: 'TPV antiguo', definition: { ...definition, classification_rules: rules } }) }))
    renderWizard(fetch)
    await openEditor()
    await openAdvanced()

    expect(screen.getByText('Transporte: DOT, POST')).toBeInTheDocument()
    expect(screen.queryByLabelText('Envíos')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: 'Fecha' }))
    await userEvent.click(screen.getByRole('checkbox', { name: /He revisado/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Guardar el perfil' }))

    await waitFor(() => expect(callsTo(fetch, `PUT ${PROFILE}`)).toHaveLength(1))
    expect(callsTo(fetch, `PUT ${PROFILE}`)[0].json).toMatchObject({
      classification_rules: rules, duplicate_key: ['transaction_date'] })
  })
})
