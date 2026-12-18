/** Textos del asistente que describen el archivo y los perfiles que no encajan. */

import type { Inspection, ProfileFit } from '../../api/types'
import { formatInteger } from '../../format'

/** «CSV · 2 columnas · 1 fila» o «Excel, hoja «Ventas» · 12 columnas · más de 10.000 filas». */
export function describeFile(inspection: Inspection): string {
  const format = inspection.format === 'xlsx'
    ? `Excel${inspection.reading.sheet_name ? `, hoja «${inspection.reading.sheet_name}»` : ''}`
    : 'CSV'
  const columns = plural(inspection.columns.length, 'columna', 'columnas')
  const rows = inspection.scan_complete
    ? plural(inspection.rows_scanned, 'fila', 'filas')
    : `más de ${formatInteger(inspection.rows_scanned)} filas`
  return `${format} · ${columns} · ${rows}`
}

function plural(count: number, one: string, many: string): string {
  return `${formatInteger(count)} ${count === 1 ? one : many}`
}

/** Por qué un perfil no sirve para este archivo, en una frase. */
export function misfitReason(profile: ProfileFit): string {
  if (profile.problem) {
    const problem = profile.problem.replace(/\.$/, '')
    return `No puede leer el archivo: ${problem}.`
  }
  const names = profile.missing_columns.map((c) => `«${c}»`)
  if (names.length === 1) return `Le falta la columna ${names[0]}.`
  const list = `${names.slice(0, -1).join(', ')} y ${names[names.length - 1]}`
  return `Le faltan las columnas ${list}.`
}

/** Identifica el archivo elegido en las claves de caché de sus lecturas. */
export function fileKey(file: File): string {
  return `${file.name}:${file.size}:${file.lastModified}`
}
