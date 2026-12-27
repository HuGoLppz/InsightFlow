/**
 * Las opciones avanzadas de un perfil ya creado (D70): de su definición a lo que se edita, y vuelta.
 *
 * Las reglas se rehacen solo si son exactamente las que habría escrito el asistente. En las
 * demás (las plantillas, o un perfil creado con la API) las referencias se ven y no se tocan.
 * Lo que el usuario no cambia se guarda como estaba, también lo que esta pantalla no sabe mostrar.
 */

import {
  advancedProblems, documentPrefixes, NO_ADVANCED, parseCountries, PREFIX_STATUSES, SPECIAL_KINDS, splitList,
  type AdvancedOptions, type PrefixStatus,
} from './advanced'
import { classificationRules, type LineStatus, type ReturnsMode, type Rule } from './newProfile'
import { t } from '../../i18n'

export type EditableDefinition = {
  columns: Record<string, string>
  classification_rules?: unknown
  document_status_prefixes?: Record<string, string>
  country_codes?: Record<string, string | null>
  duplicate_key?: string[] | null
}

export type EditableAdvanced = {
  options: AdvancedOptions
  /** Cómo hizo el asistente las reglas; null si no son suyas. */
  wizard: { hasStatus: boolean, returns: ReturnsMode } | null
  /** Las reglas por referencia, para enseñarlas cuando no se pueden cambiar. */
  references: { description: string, refs: string }[]
}

type AnyRule = Rule & Record<string, unknown>

/** Una regla sin sus campos vacíos y con los conjuntos ordenados: la API los devuelve así. */
function canonical(rule: AnyRule): string {
  const entries = Object.entries(rule)
    .filter(([, value]) => value !== null && value !== undefined)
    .map(([key, value]) => [key, Array.isArray(value) ? [...value].sort() : value] as const)
  return JSON.stringify(entries.sort(([a], [b]) => (a < b ? -1 : 1)))
}

const refsOf = (rule: AnyRule) => [
  ...(rule.product_refs ?? []), ...(rule.product_ref_prefix ? [`${rule.product_ref_prefix}*`] : []),
]

export function readAdvanced(definition: EditableDefinition): EditableAdvanced {
  const rules = (definition.classification_rules ?? []) as AnyRule[]
  const prefixes = Object.entries(definition.document_status_prefixes ?? {})
  const withStatus = (status: PrefixStatus) => prefixes
    .filter(([p, s]) => s === status && splitList(p)[0] === p).map(([p]) => p).join(', ')
  const base: AdvancedOptions = {
    refs: NO_ADVANCED.refs,
    prefixes: { cancelled: withStatus('cancelled'), pending: withStatus('pending'), returned: withStatus('returned') },
    countries: Object.entries(definition.country_codes ?? {})
      .map(([label, code]) => `${label} = ${code ?? ''}`.trimEnd()).join('\n'),
    duplicate_key: definition.duplicate_key ?? [],
  }
  const refs = { ...NO_ADVANCED.refs }
  for (const [kind, description] of SPECIAL_KINDS) {
    refs[kind] = rules.filter((r) => r.line_type === kind && r.description === description).flatMap(refsOf).join(', ')
  }

  const saved = rules.map(canonical).join()
  for (const hasStatus of [true, false]) {
    for (const returns of ['negative', 'none', 'status'] as const) {
      if (classificationRules(hasStatus, returns, { ...base, refs }).map((r) => canonical(r as AnyRule)).join() === saved) {
        return { options: { ...base, refs }, wizard: { hasStatus, returns }, references: [] }
      }
    }
  }
  const references = rules.filter((rule) => refsOf(rule).length > 0)
    .map((rule) => ({ description: rule.description, refs: refsOf(rule).join(', ') }))
  return { options: base, wizard: null, references }
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)

/** Las entradas guardadas que la pantalla no puede representar: se conservan al guardar. */
function hidden<T>(saved: Record<string, T>, shown: Record<string, T>): Record<string, T> {
  return Object.fromEntries(Object.entries(saved).filter(([key]) => !(key in shown)))
}

/** Solo lo que cambia de la definición. */
export function advancedChanges(definition: EditableDefinition, start: EditableAdvanced, edited: AdvancedOptions,
                                columns: Record<string, string>): Partial<EditableDefinition> {
  const changes: Partial<EditableDefinition> = {}
  const prefixesChanged = !same(edited.prefixes, start.options.prefixes)
  if (prefixesChanged) {
    const kept = hidden(definition.document_status_prefixes ?? {}, documentPrefixes(start.options))
    // El importador usa el primero que encaja: van antes los más largos.
    changes.document_status_prefixes = Object.fromEntries(
      Object.entries({ ...kept, ...documentPrefixes(edited) }).sort(([a], [b]) => b.length - a.length))
  }
  if (edited.countries !== start.options.countries) {
    const kept = hidden(definition.country_codes ?? {}, parseCountries(start.options.countries).codes)
    changes.country_codes = { ...kept, ...parseCountries(edited.countries).codes }
  }
  if (start.wizard && (prefixesChanged || !same(edited.refs, start.options.refs))) {
    changes.classification_rules = classificationRules(start.wizard.hasStatus, start.wizard.returns, edited)
  }
  // Solo campos que se siguen leyendo del archivo; ninguno: la fila entera (D4).
  const key = edited.duplicate_key.filter((field) => field in columns)
  if (!same(key, definition.duplicate_key ?? [])) changes.duplicate_key = key.length ? key : null
  return changes
}

/** Lo que impide guardar los cambios de las opciones avanzadas. */
export function editProblems(start: EditableAdvanced, edited: AdvancedOptions,
                             columns: Record<string, string>): string[] {
  if (same(edited, start.options)) return []
  const found = advancedProblems(columns, edited)
  if (start.wizard?.returns === 'status' && !start.wizard.hasStatus && !splitList(edited.prefixes.returned).length) {
    found.push(t('Este perfil reconoce las devoluciones por el prefijo del pedido: deja al menos uno.'))
  }
  return found
}

/** Prefijos nuevos que las reglas de un perfil ajeno al asistente no tienen en cuenta. */
export function unusedPrefixes(definition: EditableDefinition, start: EditableAdvanced,
                               edited: AdvancedOptions): string[] {
  if (start.wizard) return []
  const used = new Set(((definition.classification_rules ?? []) as AnyRule[])
    .flatMap((rule) => (rule.statuses ?? []) as LineStatus[]))
  return PREFIX_STATUSES.filter((status) => !used.has(status)).flatMap((status) => {
    const before = splitList(start.options.prefixes[status])
    return splitList(edited.prefixes[status]).filter((prefix) => !before.includes(prefix))
  })
}
