/**
 * Cómo están escritos los números y las fechas del archivo, según las columnas elegidas (D133).
 * La API dice lo que se deduce de cada columna; aquí se junta lo de las que se van a leer. Si
 * no se puede saber, se pregunta.
 */

import type { Inspection } from '../../api/types'

const NUMBER_FIELDS = ['amount', 'unit_price', 'quantity', 'discount_amount', 'tax_amount', 'tax_rate',
  'cost_amount', 'order_discount', 'order_shipping', 'order_refund']

type Chosen = Record<string, string>

/** El separador decimal; null si las columnas no lo aclaran o se contradicen. */
export function guessDecimal(chosen: Chosen, inspection: Inspection): '.' | ',' | null {
  const formats = NUMBER_FIELDS.filter((field) => field in chosen).map((field) => inspection.column_formats[chosen[field]])
  const found = new Set(formats.map((format) => format?.decimal ?? null).filter((decimal) => decimal !== null))
  if (found.size === 1) return [...found][0]
  // Sin ningún decimal en el archivo, da igual.
  return found.size > 1 || formats.some((format) => format?.ambiguous) ? null : '.'
}

/** Los formatos que leen todas las fechas; uno solo es seguro, y ninguno, que hay que elegirlo. */
export function guessDates(chosen: Chosen, inspection: Inspection): string[] {
  return inspection.column_formats[chosen.transaction_date]?.dates ?? []
}

/** Un valor de esa columna para enseñarlo: con decimales, si alguno los tiene. */
export function exampleOf(column: string | undefined, inspection: Inspection): string | null {
  if (!column) return null
  const index = inspection.columns.indexOf(column)
  const values = inspection.sample_rows.map((row) => row[index]).filter((value) => value !== null && value !== undefined)
  return values.find((value) => /\d[.,]\d/.test(value)) ?? values[0] ?? null
}
