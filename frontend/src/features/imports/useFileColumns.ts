/**
 * Estado común de los editores de perfiles: cómo leer el archivo, su lectura con
 * esas opciones (T36) y qué columna es cada campo.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import type { InspectChoices } from '../../api/client'
import { useApi } from '../../api/context'
import type { Company, Inspection } from '../../api/types'
import { fileKey } from './describe'
import type { Mapping } from './editorParts'
import { FIELDS } from './fields'
import { t } from '../../i18n'

export const absentColumns = () => t('Faltan columnas en este archivo: di cuál es ahora cada una, o quítalas.')

export function useFileColumns(company: Company, file: File, startChoices: () => InspectChoices,
                               startMapping: (inspection: Inspection) => Mapping) {
  const api = useApi()
  const [choices, setChoices] = useState<InspectChoices>(startChoices)
  const read = useQuery({
    queryKey: ['inspect', company.id, fileKey(file), choices],
    queryFn: () => api.inspectImport(company.id, file, choices),
    placeholderData: keepPreviousData,
    // La clave lleva el archivo y las opciones: leerlo otra vez daría lo mismo, y es subirlo entero.
    staleTime: Infinity,
  })
  const [mapping, setMapping] = useState<Mapping | null>(null)
  // La primera lectura fija el punto de partida; las siguientes no lo cambian.
  if (mapping === null && read.data) setMapping(startMapping(read.data))

  const columns = read.data?.columns ?? []
  const present = (column: string | null): column is string => column !== null && columns.includes(column)
  /** Campo → columna, solo las asignadas que están en el archivo: lo que se guarda. */
  const chosen: Record<string, string> = {}
  for (const field of FIELDS) {
    const column = mapping?.[field].column ?? null
    if (present(column)) chosen[field] = column
  }
  const missing: string[] = []
  if (mapping) {
    if (!chosen.transaction_date) missing.push(t('Falta la columna de la fecha.'))
    if (!chosen.amount && !(chosen.quantity && chosen.unit_price)) {
      missing.push(t('Falta la columna del importe, o las de cantidad y precio unitario.'))
    }
  }

  return {
    choices,
    changeChoices: (change: InspectChoices) => setChoices((c) => ({ ...c, ...change })),
    read,
    mapping,
    /** Qué dato es una columna: `field`, en vez de `previous`. Vacíos: ninguno. */
    assign: (column: string, previous: string, field: string) => setMapping((m) => ({
      ...m!,
      ...(previous ? { [previous]: { column: null, suggested: false } } : {}),
      ...(field ? { [field]: { column, suggested: false } } : {}),
    })),
    chosen,
    missing,
    absent: mapping !== null && FIELDS.some((f) => mapping[f].column !== null && !present(mapping[f].column)),
    pendingSuggestions: mapping !== null && FIELDS.some((f) => mapping[f].suggested && present(mapping[f].column)),
    /** Hay una lectura del archivo con las opciones actuales y un punto de partida. */
    loaded: mapping !== null && !read.isError && !read.isPlaceholderData && read.data !== undefined,
  }
}

/** Las opciones de lectura que se guardan en el perfil, según el formato. */
export function readingOf(excel: boolean, choices: InspectChoices) {
  return excel
    ? { sheet_name: choices.sheet_name ?? null, skip_rows: choices.skip_rows ?? 0 }
    : { encoding: choices.encoding ?? 'utf-8', csv_delimiter: choices.csv_delimiter ?? ',',
        skip_rows: choices.skip_rows ?? 0 }
}
