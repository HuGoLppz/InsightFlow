/**
 * Un perfil nuevo creado con el asistente: de las respuestas del usuario a la
 * definición que se envía a la API, con sus reglas de clasificación (D38, D41, D42).
 */

import { describe, expect, it } from 'vitest'
import { NO_ADVANCED, type AdvancedOptions } from './advanced'
import advancedProfile from '../../../../backend/tests/fixtures/wizard_advanced_profile.json'
import { buildDefinition, classificationRules, problems, type RuleOptions } from './newProfile'

const options = (overrides: Partial<RuleOptions> = {}): RuleOptions => ({
  name: 'Tienda online',
  timezone: 'Europe/Madrid',
  date_format: null,
  decimal_separator: '.',
  thousands_separator: null,
  currency: 'EUR',
  tax_mode: 'unknown',
  default_tax_rate: '',
  discount_applied: null,
  discount_basis: 'line',
  cost_basis: null,
  uppercase_product_ref: false,
  status_values: {},
  returns: 'negative',
  advanced: NO_ADVANCED,
  ...overrides,
})

const kinds = (rules: ReturnType<typeof classificationRules>) =>
  rules.map((r) => [r.line_type, r.statuses ?? null, r.amount_sign ?? null, r.force_sign ?? null])

describe('reglas de clasificación', () => {
  it('devoluciones en negativo: lo negativo es devolución y lo positivo, venta (D38)', () => {
    expect(kinds(classificationRules(false, 'negative'))).toEqual([
      ['return', null, 'negative', null],
      ['sale', null, 'positive', null],
    ])
  })

  it('sin devoluciones: una línea negativa es «otra», que avisa al importar (D42)', () => {
    expect(kinds(classificationRules(false, 'none'))).toEqual([
      ['other', null, 'negative', null],
      ['sale', null, 'positive', null],
    ])
  })

  it('con estado, lo pendiente no es venta (D41) y lo anulado es una anulación', () => {
    expect(kinds(classificationRules(true, 'negative'))).toEqual([
      ['cancellation', ['cancelled'], null, 'negative'],
      ['other', ['pending'], null, null],
      ['return', null, 'negative', null],
      ['sale', ['completed'], 'positive', null],
    ])
  })

  it('devoluciones por estado: «devuelto» y «reembolsado», con el signo en negativo', () => {
    expect(kinds(classificationRules(true, 'status'))).toEqual([
      ['cancellation', ['cancelled'], null, 'negative'],
      ['other', ['pending'], null, null],
      ['return', ['refunded', 'returned'], null, 'negative'],
      ['sale', ['completed'], 'positive', null],
    ])
  })

  it('cada regla dice por qué existe', () => {
    for (const rule of classificationRules(true, 'status')) expect(rule.description).not.toBe('')
  })
})

describe('definición', () => {
  const columns = { transaction_date: 'Fecha', amount: 'Total' }
  const csv = { encoding: 'utf-8', csv_delimiter: ';', skip_rows: 1 }

  it('reúne columnas, lectura y opciones; sin moneda ni tipo de impuesto si no se dan', () => {
    const definition = buildDefinition(columns, csv, options({ currency: '', tax_mode: 'excluded',
                                                               default_tax_rate: '21' }))
    expect(definition).toMatchObject({
      name: 'Tienda online', columns, encoding: 'utf-8', csv_delimiter: ';', skip_rows: 1,
      timezone: 'Europe/Madrid', date_format: null, decimal_separator: '.', thousands_separator: null,
      currency: null, tax_mode: 'excluded', default_tax_rate: null, discount_basis: 'line',
      discount_applied: null, uppercase_product_ref: false, status_values: {},
    })
    expect(definition.classification_rules).toEqual(classificationRules(false, 'negative'))
  })

  it('con impuestos incluidos guarda el tipo; la moneda va en mayúsculas', () => {
    const definition = buildDefinition(columns, csv, options({ currency: 'eur', tax_mode: 'included',
                                                               default_tax_rate: '21' }))
    expect(definition.currency).toBe('EUR')
    expect(definition.default_tax_rate).toBe('21')
  })

  it('con columna de estado, traduce sus valores y usa las reglas con estado', () => {
    const definition = buildDefinition({ ...columns, status: 'Estado' }, csv, options({
      returns: 'status', status_values: { Pagado: 'completed', Devuelto: 'returned' },
    }))
    expect(definition.status_values).toEqual({ Pagado: 'completed', Devuelto: 'returned' })
    expect(definition.classification_rules).toEqual(classificationRules(true, 'status'))
  })

  it('sin columna de estado no guarda traducciones de estados', () => {
    const definition = buildDefinition(columns, csv, options({ status_values: { Pagado: 'completed' } }))
    expect(definition.status_values).toEqual({})
  })
})

describe('lo que falta para probar el perfil', () => {
  const columns = { transaction_date: 'Fecha', amount: 'Total' }
  const statusValues = ['Pagado', 'Devuelto']

  it('nada, con un perfil completo', () => {
    expect(problems(columns, options(), [])).toEqual([])
  })

  it('el nombre y cómo vienen las devoluciones, sin nada elegido de entrada (D38)', () => {
    expect(problems(columns, options({ name: ' ', returns: null }), [])).toEqual([
      'Ponle un nombre al perfil.',
      'Elige cómo indica el archivo las devoluciones.',
    ])
  })

  it('la moneda, si no hay columna, y con tres letras', () => {
    expect(problems(columns, options({ currency: '' }), []))
      .toEqual(['Indica la moneda: el archivo no tiene columna de moneda.'])
    expect(problems(columns, options({ currency: 'euros' }), []))
      .toEqual(['La moneda es un código de tres letras, como EUR.'])
    expect(problems({ ...columns, currency: 'Divisa' }, options({ currency: '' }), [])).toEqual([])
  })

  it('el impuesto: con importes que lo incluyen, de dónde sale; con su columna, si lo incluyen', () => {
    expect(problems(columns, options({ tax_mode: 'included' }), []))
      .toEqual(['Indica el tipo de impuesto: el archivo no tiene columna de impuesto.'])
    expect(problems(columns, options({ tax_mode: 'included', default_tax_rate: '21' }), [])).toEqual([])
    expect(problems({ ...columns, tax_rate: 'IVA' }, options({ tax_mode: 'unknown' }), []))
      .toEqual(['Indica si los importes incluyen el impuesto: el archivo tiene una columna de impuesto.'])
  })

  it('el descuento: si el importe ya lo tiene restado', () => {
    expect(problems({ ...columns, cost_amount: 'Coste' }, options(), []))
      .toEqual(['Indica si el coste es de una unidad o de toda la línea.'])
    expect(problems({ ...columns, cost_amount: 'Coste' }, options({ cost_basis: 'unit' }), [])).toEqual([])
    expect(problems({ ...columns, discount_amount: 'Dto' }, options(), []))
      .toEqual(['Indica si el importe ya tiene el descuento restado.'])
  })

  it('el estado: cada valor traducido y, si las devoluciones van por estado, alguno que lo sea', () => {
    const withStatus = { ...columns, status: 'Estado' }
    expect(problems(withStatus, options({ status_values: { Pagado: 'completed' } }), statusValues))
      .toEqual(['Indica qué significa el estado «Devuelto».'])
    expect(problems(withStatus, options({ returns: 'status', status_values: { Pagado: 'completed',
                                                                             Devuelto: 'completed' } }),
                    statusValues))
      .toEqual(['Ningún estado significa «Devuelto» ni «Reembolsado».'])
    expect(problems(columns, options({ returns: 'status' }), []))
      .toEqual(['Para indicar las devoluciones con un estado, asigna la columna de estado.'])
  })
})

describe('opciones avanzadas (D64)', () => {
  const advanced = (change: Partial<AdvancedOptions> = {}): AdvancedOptions => ({ ...NO_ADVANCED, ...change })
  const refs = { ...NO_ADVANCED.refs, shipping: 'POST, env*', discount: 'VALE' }
  const prefixes = { cancelled: 'C', pending: '', returned: 'CR' }
  const columns = { transaction_date: 'Fecha', quantity: 'Uds', unit_price: 'Precio', document_id: 'Pedido',
                    product_ref: 'Ref', country: 'País' }

  it('manda lo anulado y lo pendiente, luego la referencia, y después devoluciones y ventas', () => {
    const rules = classificationRules(true, 'status', advanced({ refs }))
    expect(rules.map((r) => [r.line_type, r.product_refs ?? r.product_ref_prefix ?? r.statuses?.[0]])).toEqual([
      ['cancellation', 'cancelled'], ['other', 'pending'],
      ['shipping', ['POST']], ['shipping', ['POST']], ['shipping', 'env'], ['shipping', 'env'],
      ['discount', ['VALE']],
      ['return', 'refunded'], ['sale', 'completed'],
    ])
    // Un envío devuelto sigue siendo envío, en negativo.
    expect(rules[2]).toMatchObject({ statuses: ['refunded', 'returned'], force_sign: 'negative' })
    expect(rules[3].force_sign).toBeUndefined()
  })

  it('un prefijo da el estado aunque no haya columna, y la venta no lo exige', () => {
    expect(kinds(classificationRules(false, 'none', advanced({ prefixes })))).toEqual([
      ['cancellation', ['cancelled'], null, 'negative'],
      ['return', ['refunded', 'returned'], null, 'negative'],
      ['other', null, 'negative', null],
      ['sale', null, 'positive', null],
    ])
  })

  it('genera el perfil que comprueba el backend (test_wizard_advanced_profile.py)', () => {
    const definition = buildDefinition(columns, { encoding: 'utf-8', csv_delimiter: ',', skip_rows: 0 }, options({
      name: 'Avanzado', returns: 'negative',
      advanced: { refs, prefixes, countries: 'EIRE = ie\nSin especificar =', duplicate_key: ['document_id', 'product_ref', 'status'] },
    }))
    // Los prefijos largos van antes: el importador usa el primero que encaja.
    expect(Object.keys(definition.document_status_prefixes)).toEqual(['CR', 'C'])
    expect(definition).toEqual(advancedProfile)
  })

  it('sin opciones, el perfil no cambia nada', () => {
    expect(buildDefinition(columns, { encoding: 'utf-8', csv_delimiter: ',', skip_rows: 0 }, options()))
      .toMatchObject({ document_status_prefixes: {}, country_codes: {}, duplicate_key: null })
  })

  it('dice qué falta o se contradice', () => {
    const base = { transaction_date: 'Fecha', amount: 'Total' }
    expect(problems(base, options({ advanced: advanced({ refs, prefixes }) }), [])).toEqual([
      'Para usar referencias especiales, asigna la columna de referencia del producto.',
      'Para usar prefijos de pedido, asigna la columna de pedido o ticket.',
    ])
    expect(problems(columns, options({ advanced: advanced({
      refs: { ...refs, fee: 'post, *' }, prefixes: { ...prefixes, pending: 'c' }, countries: 'EIRE\nUK = GBR',
    }) }), [])).toEqual([
      'Escribe algo antes del «*» en las referencias especiales.',
      'La referencia «post» está en dos tipos distintos.',
      'El prefijo «c» está en dos estados distintos.',
      'No se entiende el país «EIRE»: escríbelo como «Texto = ES».',
      'No se entiende el país «UK = GBR»: escríbelo como «Texto = ES».',
    ])
  })

  it('las devoluciones «con un estado» valen con un prefijo', () => {
    expect(problems(columns, options({ returns: 'status', advanced: advanced({ prefixes }) }), [])).toEqual([])
  })
})
