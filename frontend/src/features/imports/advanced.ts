/**
 * Opciones avanzadas de un perfil nuevo (D64): referencias que no son productos,
 * prefijos de documento, países propios y campos para detectar posibles duplicados.
 *
 * El usuario escribe listas separadas por comas; un «*» al final significa «empieza por».
 */

import type { LineStatus, Rule } from './newProfile'
import { labels, t } from '../../i18n'

export type SpecialKind = 'shipping' | 'fee' | 'discount' | 'financial_adjustment' | 'other'
export type PrefixStatus = 'cancelled' | 'pending' | 'returned'

export type AdvancedOptions = {
  /** Referencias de cada tipo, separadas por comas. */
  refs: Record<SpecialKind, string>
  /** Prefijos del número de pedido que indican cada estado, separados por comas. */
  prefixes: Record<PrefixStatus, string>
  /** Una equivalencia por línea: «texto = código»; sin código, no es un país. */
  countries: string
  /** Campos que se comparan para avisar de posibles duplicados; vacío = la fila entera. */
  duplicate_key: string[]
}

export const NO_ADVANCED: AdvancedOptions = {
  refs: { shipping: '', fee: '', discount: '', financial_adjustment: '', other: '' },
  prefixes: { cancelled: '', pending: '', returned: '' },
  countries: '',
  duplicate_key: [],
}

// La descripción va en la regla que se guarda en el perfil: es un dato y se queda en español.
export const SPECIAL_KINDS: [kind: SpecialKind, description: string][] = [
  ['shipping', 'Envío, según su referencia'], // i18n: no
  ['fee', 'Comisión, según su referencia'], // i18n: no
  ['discount', 'Descuento, según su referencia'], // i18n: no
  ['financial_adjustment', 'Ajuste, según su referencia'], // i18n: no
  ['other', 'No es una venta, según su referencia'], // i18n: no
]

export const SPECIAL_LABELS: Record<SpecialKind, string> = labels({
  shipping: 'Envíos',
  fee: 'Comisiones',
  discount: 'Descuentos',
  financial_adjustment: 'Ajustes',
  other: 'Otras que no son ventas',
})

export const PREFIX_LABELS: Record<PrefixStatus, string> = labels({
  cancelled: 'Pedidos anulados',
  pending: 'Pedidos pendientes',
  returned: 'Devoluciones',
})

export const PREFIX_STATUSES = Object.keys(PREFIX_LABELS) as PrefixStatus[]

/** «POST, ENV*» → ['POST', 'ENV*'], sin vacíos ni repetidos (no distingue mayúsculas). */
export function splitList(text: string): string[] {
  const seen = new Map<string, string>()
  for (const item of text.split(',').map((s) => s.trim()).filter((s) => s !== '')) {
    if (!seen.has(item.toUpperCase())) seen.set(item.toUpperCase(), item)
  }
  return [...seen.values()]
}

/**
 * Las reglas de las referencias especiales. Un envío devuelto sigue siendo envío,
 * en negativo (D64); los demás tipos conservan el signo del archivo.
 */
export function referenceRules(advanced: AdvancedOptions, returnsByStatus: boolean): Rule[] {
  const rules: Rule[] = []
  for (const [kind, description] of SPECIAL_KINDS) {
    const items = splitList(advanced.refs[kind])
    const exact = items.filter((item) => !item.endsWith('*'))
    const conditions: Pick<Rule, 'product_refs' | 'product_ref_prefix'>[] = [
      ...(exact.length ? [{ product_refs: exact }] : []),
      ...items.filter((item) => item.endsWith('*')).map((item) => ({ product_ref_prefix: item.slice(0, -1) })),
    ]
    for (const condition of conditions) {
      if (kind === 'shipping' && returnsByStatus) {
        rules.push({ line_type: kind, description: 'Envío devuelto', ...condition, // i18n: no
                     statuses: ['refunded', 'returned'], force_sign: 'negative' })
      }
      rules.push({ line_type: kind, description, ...condition })
    }
  }
  return rules
}

/** Prefijo → estado. El importador usa el primero que encaja: van antes los más largos. */
export function documentPrefixes(advanced: AdvancedOptions): Record<string, LineStatus> {
  return Object.fromEntries(PREFIX_STATUSES
    .flatMap((status) => splitList(advanced.prefixes[status]).map((prefix) => [prefix, status] as const))
    .sort(([a], [b]) => b.length - a.length))
}

/** Las líneas de países, y las que no se entienden. */
export function parseCountries(text: string): { codes: Record<string, string | null>, invalid: string[] } {
  const codes: Record<string, string | null> = {}
  const invalid: string[] = []
  for (const line of text.split('\n').map((l) => l.trim()).filter((l) => l !== '')) {
    const at = line.lastIndexOf('=')
    const label = line.slice(0, at).trim()
    const code = line.slice(at + 1).trim().toUpperCase()
    if (at < 1 || label === '' || !/^([A-Z]{2})?$/.test(code)) invalid.push(line)
    else codes[label] = code || null
  }
  return { codes, invalid }
}

/** Lo que falta o se contradice en las opciones avanzadas. */
export function advancedProblems(columns: Record<string, string>, advanced: AdvancedOptions): string[] {
  const found: string[] = []
  const refs = SPECIAL_KINDS.flatMap(([kind]) => splitList(advanced.refs[kind]))
  const prefixes = PREFIX_STATUSES.flatMap((status) => splitList(advanced.prefixes[status]))
  if (refs.length && !('product_ref' in columns)) {
    found.push(t('Para usar referencias especiales, asigna la columna de referencia del producto.'))
  }
  if (prefixes.length && !('document_id' in columns)) {
    found.push(t('Para usar prefijos de pedido, asigna la columna de pedido o ticket.'))
  }
  if (refs.includes('*')) found.push(t('Escribe algo antes del «*» en las referencias especiales.'))
  for (const ref of repeated(refs)) found.push(t('La referencia «{ref}» está en dos tipos distintos.', { ref }))
  for (const prefix of repeated(prefixes)) found.push(t('El prefijo «{prefix}» está en dos estados distintos.', { prefix }))
  for (const line of parseCountries(advanced.countries).invalid) {
    found.push(t('No se entiende el país «{line}»: escríbelo como «Texto = ES».', { line }))
  }
  return found
}

function repeated(items: string[]): string[] {
  const upper = items.map((item) => item.toUpperCase())
  return items.filter((_, i) => upper.indexOf(upper[i]) < i)
}
