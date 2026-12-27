/**
 * Un perfil nuevo creado con el asistente: de las respuestas del usuario a la
 * definición que se envía a la API (ImportProfile en el backend).
 *
 * Las reglas de clasificación no se escriben a mano: salen de dos respuestas,
 * si el archivo tiene columna de estado y cómo indica las devoluciones (D38). El
 * motor aplica la primera regla que encaja, y una línea que no encaja en ninguna
 * se importa como «otra» con una advertencia, igual que una clasificada como «otra».
 */

import {
  advancedProblems, documentPrefixes, NO_ADVANCED, parseCountries, referenceRules, splitList,
  type AdvancedOptions,
} from './advanced'
import { labels, t } from '../../i18n'

export type LineStatus = 'completed' | 'pending' | 'cancelled' | 'returned' | 'refunded'
/** D38: sin opción marcada de entrada (null hasta que el usuario elige). */
export type ReturnsMode = 'negative' | 'status' | 'none'

export type CostBasis = 'line' | 'unit'

export type RuleOptions = {
  name: string
  timezone: string
  /** strptime; null = fecha nativa de Excel o ISO 8601. */
  date_format: string | null
  decimal_separator: '.' | ','
  thousands_separator: '.' | ',' | ' ' | null
  /** Moneda de las líneas sin columna de moneda; vacía si no se da. */
  currency: string
  tax_mode: 'excluded' | 'included' | 'unknown'
  /** Porcentaje como texto ("21"); vacío si no se da. */
  default_tax_rate: string
  discount_applied: boolean | null
  discount_basis: 'line' | 'unit'
  /** El coste es de toda la línea o de una unidad (D79); null hasta que el usuario elige. */
  cost_basis: CostBasis | null
  uppercase_product_ref: boolean
  /** Valor de la columna de estado → estado normalizado; '' = aún sin elegir. */
  status_values: Record<string, LineStatus | ''>
  returns: ReturnsMode | null
  advanced: AdvancedOptions
}

export type Rule = {
  line_type: string
  description: string
  product_refs?: string[]
  product_ref_prefix?: string
  statuses?: LineStatus[]
  amount_sign?: 'positive' | 'negative'
  force_sign?: 'positive' | 'negative'
}

export type Reading =
  | { encoding: string, csv_delimiter: string, skip_rows: number }
  | { sheet_name: string | null, skip_rows: number }

export const STATUS_LABELS: Record<LineStatus, string> = labels({
  completed: 'Completado: es una venta',
  pending: 'Pendiente: aún no es una venta',
  cancelled: 'Anulado',
  returned: 'Devuelto',
  refunded: 'Reembolsado',
})

/** `hasStatus`: hay columna de estado. El estado también puede salir del prefijo del pedido (D64). */
// Las descripciones de las reglas se guardan en el perfil y se comparan al editarlo (D70): son
// datos, y no cambian con el idioma.
export function classificationRules(hasStatus: boolean, returns: ReturnsMode,
                                    advanced: AdvancedOptions = NO_ADVANCED): Rule[] {
  const byPrefix = (status: keyof AdvancedOptions['prefixes']) => splitList(advanced.prefixes[status]).length > 0
  const returnsByStatus = returns === 'status' || byPrefix('returned')
  const rules: Rule[] = []
  // D64: primero lo anulado y lo pendiente; después las referencias que no son productos.
  if (hasStatus || byPrefix('cancelled')) {
    rules.push({ line_type: 'cancellation', description: 'Pedido anulado', statuses: ['cancelled'], // i18n: no
                 force_sign: 'negative' })
  }
  if (hasStatus || byPrefix('pending')) {
    // D41: un pedido pendiente aún no es una venta.
    rules.push({ line_type: 'other', description: 'Pedido pendiente: todavía no es una venta', statuses: ['pending'] }) // i18n: no
  }
  rules.push(...referenceRules(advanced, returnsByStatus))
  if (returnsByStatus) {
    rules.push({ line_type: 'return', description: 'Devolución, según su estado', // i18n: no
                 statuses: ['refunded', 'returned'], force_sign: 'negative' })
  }
  if (returns === 'negative') {
    rules.push({ line_type: 'return', description: 'Devolución: línea en negativo', amount_sign: 'negative' }) // i18n: no
  } else if (returns === 'none') {
    // D42: el usuario dijo que no hay devoluciones; una línea negativa no es una
    // venta ni se adivina qué es. Queda como «otra», con su advertencia.
    rules.push({ line_type: 'other', amount_sign: 'negative',
                 description: 'Línea en negativo, aunque el perfil dice que el archivo no tiene devoluciones' }) // i18n: no
  }
  rules.push(hasStatus
    ? { line_type: 'sale', description: 'Venta completada', statuses: ['completed'], amount_sign: 'positive' } // i18n: no
    : { line_type: 'sale', description: 'Venta', amount_sign: 'positive' }) // i18n: no
  return rules
}

export function buildDefinition(columns: Record<string, string>, reading: Reading, options: RuleOptions) {
  const hasStatus = 'status' in columns
  const statusValues = hasStatus
    ? Object.fromEntries(Object.entries(options.status_values).filter(([, status]) => status !== ''))
    : {}
  const duplicateKey = options.advanced.duplicate_key.filter((field) => field in columns)
  return {
    name: options.name.trim(),
    columns,
    ...reading,
    timezone: options.timezone.trim(),
    date_format: options.date_format,
    decimal_separator: options.decimal_separator,
    thousands_separator: options.thousands_separator,
    currency: options.currency.trim() ? options.currency.trim().toUpperCase() : null,
    tax_mode: options.tax_mode,
    default_tax_rate: options.tax_mode === 'included' && options.default_tax_rate.trim()
      ? options.default_tax_rate.trim().replace(',', '.')
      : null,
    discount_basis: options.discount_basis,
    discount_applied: options.discount_applied,
    ...('cost_amount' in columns ? { cost_basis: options.cost_basis } : {}),
    uppercase_product_ref: options.uppercase_product_ref,
    status_values: statusValues,
    document_status_prefixes: documentPrefixes(options.advanced),
    country_codes: 'country' in columns ? parseCountries(options.advanced.countries).codes : {},
    classification_rules: classificationRules(hasStatus, options.returns ?? 'negative', options.advanced),
    // Solo campos que se siguen leyendo del archivo; ninguno: la fila entera (D4).
    duplicate_key: duplicateKey.length ? duplicateKey : null,
  }
}

export const missingCostBasis = () => t('Indica si el coste es de una unidad o de toda la línea.')

/**
 * Lo que falta para poder probar el perfil, en frases para el usuario. La API
 * valida además el resto (la zona horaria, el formato de los números...).
 * `statusValues`: los valores que tiene la columna de estado en el archivo.
 */
export function problems(columns: Record<string, string>, options: RuleOptions, statusValues: string[]): string[] {
  const found: string[] = []
  if (!options.name.trim()) found.push(t('Ponle un nombre al perfil.'))
  if (options.returns === null) found.push(t('Elige cómo indica el archivo las devoluciones.'))

  const currency = options.currency.trim()
  if (!currency && !('currency' in columns)) {
    found.push(t('Indica la moneda: el archivo no tiene columna de moneda.'))
  } else if (currency && !/^[A-Za-z]{3}$/.test(currency)) {
    found.push(t('La moneda es un código de tres letras, como EUR.'))
  }

  const taxColumn = 'tax_rate' in columns || 'tax_amount' in columns
  if (options.tax_mode === 'included' && !taxColumn && !options.default_tax_rate.trim()) {
    found.push(t('Indica el tipo de impuesto: el archivo no tiene columna de impuesto.'))
  }
  if (options.tax_mode === 'unknown' && taxColumn) {
    found.push(t('Indica si los importes incluyen el impuesto: el archivo tiene una columna de impuesto.'))
  }
  if ('discount_amount' in columns && options.discount_applied === null) {
    found.push(t('Indica si el importe ya tiene el descuento restado.'))
  }
  if ('cost_amount' in columns && options.cost_basis === null) found.push(missingCostBasis())

  if ('status' in columns) {
    for (const value of statusValues) {
      if (!options.status_values[value]) found.push(t('Indica qué significa el estado «{value}».', { value }))
    }
    const chosen = statusValues.map((value) => options.status_values[value])
    if (options.returns === 'status' && !splitList(options.advanced.prefixes.returned).length
        && !chosen.some((s) => s === 'returned' || s === 'refunded')) {
      found.push(t('Ningún estado significa «Devuelto» ni «Reembolsado».'))
    }
  } else if (options.returns === 'status' && !splitList(options.advanced.prefixes.returned).length) {
    found.push(t('Para indicar las devoluciones con un estado, asigna la columna de estado.'))
  }
  return [...found, ...advancedProblems(columns, options.advanced)]
}
