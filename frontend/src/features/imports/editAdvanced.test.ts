/** Opciones avanzadas de un perfil ya creado (D70): leerlas de su definición y guardar solo lo que cambia. */

import { describe, expect, it } from 'vitest'
import onlineRetail from '../../../../backend/app/services/imports/profiles/online_retail.json'
import tpv from '../../../../backend/app/services/imports/profiles/tpv_tienda.json'
import { NO_ADVANCED, type AdvancedOptions } from './advanced'
import { advancedChanges, editProblems, readAdvanced, unusedPrefixes, type EditableDefinition } from './editAdvanced'
import { classificationRules, type ReturnsMode } from './newProfile'

const columns = { document_id: 'Pedido', product_ref: 'Ref', country: 'País', status: 'Estado' }
const advanced: AdvancedOptions = {
  refs: { shipping: 'POST, ENV*', fee: 'COM', discount: '', financial_adjustment: '', other: 'M*' },
  prefixes: { cancelled: 'C', pending: '', returned: 'DEV' },
  countries: 'EIRE = IE\nSin especificar =', duplicate_key: ['document_id', 'product_ref'],
}

/** Como lo devuelve la API: los campos sin valor llegan como null. */
function saved(hasStatus: boolean, returns: ReturnsMode, options = advanced): EditableDefinition {
  return {
    columns,
    classification_rules: classificationRules(hasStatus, returns, options)
      .map((rule) => ({ document_prefix: null, zero_price: null, product_ref_prefix: null, ...rule })),
    document_status_prefixes: { DEV: 'returned', C: 'cancelled' },
    country_codes: { EIRE: 'IE', 'Sin especificar': null },
    duplicate_key: ['document_id', 'product_ref'],
  }
}

describe('perfiles del asistente', () => {
  it.each([[true, 'negative'], [true, 'none'], [true, 'status'], [false, 'negative'], [false, 'none'],
           [false, 'status']] as const)('reconoce sus reglas (estado: %s, devoluciones: %s)', (hasStatus, returns) => {
    const start = readAdvanced(saved(hasStatus, returns))
    expect(start.wizard).toEqual({ hasStatus, returns })
    expect(start.options).toEqual(advanced)
    expect(advancedChanges(saved(hasStatus, returns), start, start.options, columns)).toEqual({})
  })

  it('al cambiar una referencia rehace las reglas como las haría el asistente', () => {
    const definition = saved(true, 'negative')
    const edited = { ...advanced, refs: { ...advanced.refs, fee: 'COM, BANCO' } }
    expect(advancedChanges(definition, readAdvanced(definition), edited, columns))
      .toEqual({ classification_rules: classificationRules(true, 'negative', edited) })
  })

  it('un prefijo nuevo trae su regla', () => {
    const definition = saved(false, 'negative')
    const edited = { ...advanced, prefixes: { ...advanced.prefixes, pending: 'P' } }
    const changes = advancedChanges(definition, readAdvanced(definition), edited, columns)
    expect(changes.document_status_prefixes).toEqual({ DEV: 'returned', C: 'cancelled', P: 'pending' })
    expect(changes.classification_rules).toEqual(classificationRules(false, 'negative', edited))
  })

  it('no deja sin prefijo a un perfil que solo reconoce así las devoluciones', () => {
    const start = readAdvanced(saved(false, 'status'))
    const edited = { ...advanced, prefixes: { ...advanced.prefixes, returned: '' } }
    expect(editProblems(start, edited, columns)).toHaveLength(1)
    expect(editProblems(start, advanced, columns)).toEqual([])
  })
})

describe('perfiles con otras reglas', () => {
  it.each([['Online Retail', onlineRetail], ['TPV', tpv]])('%s: las reglas no se tocan', (_, profile) => {
    const definition = profile as EditableDefinition
    const start = readAdvanced(definition)
    expect(start.wizard).toBeNull()
    const edited = { ...start.options, prefixes: { ...start.options.prefixes, cancelled: 'X' }, countries: 'EIRE = IE' }
    const changes = advancedChanges(definition, start, edited, definition.columns)
    expect(changes).toEqual({ document_status_prefixes: { X: 'cancelled' }, country_codes: { EIRE: 'IE' } })
  })

  it('enseña sus referencias y avisa si un prefijo nuevo no cambiaría nada', () => {
    const definition = onlineRetail as EditableDefinition
    const start = readAdvanced(definition)
    expect(start.references).toContainEqual({ description: 'Envío o transporte', refs: 'C2, DOT, POST' })
    expect(start.references).toContainEqual({ description: 'Vale regalo', refs: 'gift_0001_*' })
    const edited = { ...start.options, prefixes: { ...start.options.prefixes, pending: 'P' } }
    expect(unusedPrefixes(definition, start, start.options)).toEqual([])
    expect(unusedPrefixes(definition, start, edited)).toEqual(['P'])
  })
})

it('conserva lo guardado que la pantalla no sabe mostrar', () => {
  const definition: EditableDefinition = {
    columns, classification_rules: [],
    document_status_prefixes: { 'R,1': 'returned', OK: 'completed', C: 'cancelled' },
  }
  const start = readAdvanced(definition)
  const edited = { ...start.options, prefixes: { ...start.options.prefixes, cancelled: 'X' } }
  expect(advancedChanges(definition, start, edited, columns).document_status_prefixes)
    .toEqual({ 'R,1': 'returned', OK: 'completed', X: 'cancelled' })
})

it('los duplicados solo usan campos que se siguen leyendo; sin ninguno, la fila entera', () => {
  const definition: EditableDefinition = { columns, classification_rules: [], duplicate_key: ['document_id'] }
  const start = readAdvanced(definition)
  expect(advancedChanges(definition, start, start.options, { product_ref: 'Ref' })).toEqual({ duplicate_key: null })
  expect(advancedChanges(definition, start, { ...NO_ADVANCED, duplicate_key: ['product_ref'] }, columns))
    .toEqual({ duplicate_key: ['product_ref'] })
})
