/** Textos del asistente que describen el archivo y los perfiles que no encajan. */

import type { Inspection, ProfileFit } from '../../api/types'
import { formatInteger } from '../../format'
import { t, tn } from '../../i18n'

/** «CSV · 2 columnas · 1 fila» o «Excel, hoja «Ventas» · 12 columnas · más de 10.000 filas». */
export function describeFile(inspection: Inspection): string {
  const format = inspection.format === 'xlsx'
    ? inspection.reading.sheet_name ? t('Excel, hoja «{sheet}»', { sheet: inspection.reading.sheet_name }) : 'Excel' // i18n: no
    : 'CSV'
  const columns = tn('{n} columna', '{n} columnas', { n: inspection.columns.length })
  const rows = inspection.scan_complete
    ? tn('{n} fila', '{n} filas', { n: inspection.rows_scanned })
    : t('más de {count} filas', { count: formatInteger(inspection.rows_scanned) })
  return `${format} · ${columns} · ${rows}`
}

/** Por qué un perfil no sirve para este archivo, en una frase. */
export function misfitReason(profile: ProfileFit): string {
  if (profile.problem) {
    const problem = profile.problem.replace(/\.$/, '')
    return t('No puede leer el archivo: {problem}.', { problem })
  }
  const names = profile.missing_columns.map((column) => t('«{column}»', { column }))
  if (names.length === 1) return t('Le falta la columna {column}.', { column: names[0] })
  return t('Le faltan las columnas {columns} y {last}.', {
    columns: names.slice(0, -1).join(', '), last: names[names.length - 1],
  })
}

/** Identifica el archivo elegido en las claves de caché de sus lecturas. */
export function fileKey(file: File): string {
  return `${file.name}:${file.size}:${file.lastModified}`
}
