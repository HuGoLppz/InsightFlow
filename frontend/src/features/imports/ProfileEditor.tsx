/**
 * Corregir un perfil que no encaja con el archivo (D40): cómo leerlo y qué columna
 * es cada campo. El resto del perfil (formatos, reglas, moneda...) no cambia.
 *
 * Cada cambio de lectura vuelve a leer el archivo (T36), así que las columnas y los
 * ejemplos son siempre los de la lectura elegida. Las columnas sugeridas por su
 * nombre (D39) se marcan y hay que revisarlas antes de guardar.
 */

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { InspectChoices } from '../../api/client'
import type { Company, Inspection, Profile, ProfileDefinition } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { DELIMITERS, ENCODINGS, FIELD_GROUPS, FIELDS } from './fields'

type Props = {
  company: Company
  file: File
  /** La lectura con valores detectados, la que mostró el paso «Perfil». */
  inspection: Inspection
  profileId: string
  /** Tras guardar: el archivo leído de nuevo, para ver si el perfil ya encaja. */
  onSaved: (profileId: string, inspection: Inspection) => void
  onCancel: () => void
}

export function ProfileEditor({ company, file, inspection, profileId, onSaved, onCancel }: Props) {
  const api = useApi()
  const profile = useQuery({
    queryKey: ['profile', company.id, profileId],
    queryFn: () => api.getProfile(company.id, profileId),
  })
  const name = inspection.profiles.find((p) => p.id === profileId)?.name ?? profile.data?.name ?? ''

  return (
    <div className="card stack">
      <div className="row step-head">
        <div>
          <h2>Corregir el perfil «{name}»</h2>
          <p className="muted">
            Indica cómo leer el archivo y qué columna es cada dato. El resto del perfil no cambia, y
            las cargas ya hechas conservan su propia copia.
          </p>
        </div>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onCancel}>
          Volver a los perfiles
        </button>
      </div>
      {profile.isPending && <p className="muted">Cargando el perfil…</p>}
      <ErrorMessage error={profile.error} />
      {profile.data && (
        <EditorForm company={company} file={file} detected={inspection} profile={profile.data}
                    onSaved={onSaved} />
      )}
    </div>
  )
}

type Definition = ProfileDefinition & {
  encoding?: string, csv_delimiter?: string, skip_rows?: number, sheet_name?: string | null,
  currency?: string | null,
}
/** Por campo, la columna elegida (puede no estar en el archivo) y si es una sugerencia sin revisar. */
type Mapping = Record<string, { column: string | null, suggested: boolean }>

function EditorForm({ company, file, detected, profile, onSaved }: {
  company: Company, file: File, detected: Inspection, profile: Profile,
  onSaved: (profileId: string, inspection: Inspection) => void,
}) {
  const api = useApi()
  const queryClient = useQueryClient()
  const definition = profile.definition as unknown as Definition
  const excel = detected.format === 'xlsx'
  const [choices, setChoices] = useState<InspectChoices>(() => initialChoices(definition, detected, profile.id))
  const read = useQuery({
    queryKey: ['inspect', company.id, fileKey(file), choices],
    queryFn: () => api.inspectImport(company.id, file, choices),
    placeholderData: keepPreviousData,
  })
  const [mapping, setMapping] = useState<Mapping | null>(null)
  const [reviewed, setReviewed] = useState(false)
  // La primera lectura fija el punto de partida: las columnas del perfil y, en las
  // que faltan, las sugerencias. Las lecturas siguientes no lo cambian.
  if (mapping === null && read.data) setMapping(initialMapping(definition, read.data))

  const save = useMutation({
    mutationFn: async (columns: Record<string, string>) => {
      const reading = excel
        ? { sheet_name: choices.sheet_name ?? null, skip_rows: choices.skip_rows ?? 0 }
        : { encoding: choices.encoding!, csv_delimiter: choices.csv_delimiter!, skip_rows: choices.skip_rows ?? 0 }
      const updated = { ...definition, ...reading, columns } as ProfileDefinition
      await api.updateProfile(company.id, profile.id, updated)
      return api.inspectImport(company.id, file)
    },
    onSuccess: (inspection) => {
      void queryClient.invalidateQueries({ queryKey: ['profile', company.id, profile.id] })
      void queryClient.invalidateQueries({ queryKey: ['profiles', company.id] })
      onSaved(profile.id, inspection)
    },
  })

  const current = read.data
  const columns = current?.columns ?? []
  const present = (column: string | null): column is string => column !== null && columns.includes(column)
  const assigned = (field: string) => mapping !== null && present(mapping[field].column)
  const missing: string[] = []
  if (mapping) {
    if (!assigned('transaction_date')) missing.push('Falta la columna de la fecha.')
    if (!assigned('amount') && !(assigned('quantity') && assigned('unit_price'))) {
      missing.push('Falta la columna del importe, o las de cantidad y precio unitario.')
    }
    if (!assigned('currency') && !definition.currency) {
      missing.push('Falta la columna de la moneda: el perfil no tiene una moneda fija.')
    }
  }
  const absent = mapping !== null && FIELDS.some((f) => mapping[f].column !== null && !present(mapping[f].column))
  const pendingSuggestions = mapping !== null && FIELDS.some((f) => mapping[f].suggested && assigned(f))
  const ready = mapping !== null && !read.isError && !read.isPlaceholderData && missing.length === 0
    && !absent && (!pendingSuggestions || reviewed)

  function choose(field: string, column: string) {
    setMapping((m) => ({ ...m!, [field]: { column: column || null, suggested: false } }))
  }

  function submit() {
    const chosen: Record<string, string> = {}
    for (const field of FIELDS) {
      const column = mapping![field].column
      if (present(column)) chosen[field] = column
    }
    save.mutate(chosen)
  }

  return (
    <form className="stack" onSubmit={(e) => { e.preventDefault(); if (ready) submit() }}>
      <fieldset className="reading">
        <legend className="field-label">Cómo leer el archivo</legend>
        <ReadingControls excel={excel} sheets={detected.sheets} choices={choices}
                         onChange={(change) => setChoices((c) => ({ ...c, ...change }))} />
      </fieldset>
      {read.isFetching && <p className="muted">Leyendo el archivo…</p>}
      <ErrorMessage error={read.error} />
      {current && mapping && (
        FIELD_GROUPS.map((group) => (
          <ColumnTable key={group.title} title={group.title} fields={group.fields} inspection={current}
                       mapping={mapping} profileColumns={definition.columns} onChoose={choose} />
        ))
      )}
      {missing.map((message) => <p key={message} className="notice">{message}</p>)}
      {absent && (
        <p className="notice">
          Hay columnas que no están en este archivo: elige otra o déjalas sin asignar.
        </p>
      )}
      {pendingSuggestions && (
        <label className="check">
          <input type="checkbox" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} />
          <span>He revisado las columnas sugeridas por su nombre (marcadas como «Sugerida»).</span>
        </label>
      )}
      <div className="row">
        <button type="submit" className="btn btn-primary" disabled={!ready || save.isPending}>
          Guardar el perfil
        </button>
        {save.isPending && <span className="muted">Guardando…</span>}
      </div>
      <ErrorMessage error={save.error} />
    </form>
  )
}

function ReadingControls({ excel, sheets, choices, onChange }: {
  excel: boolean, sheets: string[], choices: InspectChoices, onChange: (change: InspectChoices) => void,
}) {
  const encodings = ENCODINGS.some(([value]) => value === choices.encoding)
    ? ENCODINGS
    : [...ENCODINGS, [choices.encoding ?? '', choices.encoding ?? ''] as [string, string]]
  return (
    <div className="reading-grid">
      {excel
        ? (
          <div className="field">
            <label htmlFor="reading-sheet">Hoja</label>
            <select id="reading-sheet" className="select" value={choices.sheet_name ?? ''}
                    onChange={(e) => onChange({ sheet_name: e.target.value })}>
              {sheets.map((sheet) => <option key={sheet} value={sheet}>{sheet}</option>)}
            </select>
          </div>
        )
        : (
          <>
            <div className="field">
              <label htmlFor="reading-encoding">Codificación</label>
              <select id="reading-encoding" className="select" value={choices.encoding ?? ''}
                      onChange={(e) => onChange({ encoding: e.target.value })}>
                {encodings.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </div>
            <div className="field">
              <label htmlFor="reading-delimiter">Separador</label>
              <select id="reading-delimiter" className="select" value={choices.csv_delimiter ?? ''}
                      onChange={(e) => onChange({ csv_delimiter: e.target.value })}>
                {DELIMITERS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </div>
          </>
        )}
      <div className="field">
        <label htmlFor="reading-skip">Filas antes de la cabecera</label>
        <input id="reading-skip" type="number" min={0} max={1000} className="input"
               value={choices.skip_rows ?? 0}
               onChange={(e) => {
                 const rows = Number.parseInt(e.target.value, 10)
                 if (Number.isInteger(rows) && rows >= 0 && rows <= 1000) onChange({ skip_rows: rows })
               }} />
      </div>
    </div>
  )
}

function ColumnTable({ title, fields, inspection, mapping, profileColumns, onChoose }: {
  title: string, fields: [string, string][], inspection: Inspection, mapping: Mapping,
  profileColumns: Record<string, string>, onChoose: (field: string, column: string) => void,
}) {
  const { columns } = inspection
  return (
    <div className="table-wrap">
      <table className="table column-table">
        <caption>{title}</caption>
        <thead>
          <tr>
            <th scope="col">Dato</th>
            <th scope="col">Columna del archivo</th>
            <th scope="col">En el archivo</th>
          </tr>
        </thead>
        <tbody>
          {fields.map(([field, label]) => {
            const { column, suggested } = mapping[field]
            const inFile = column !== null && columns.includes(column)
            const previous = profileColumns[field]
            const notes: string[] = []
            if (previous && !columns.includes(previous)) {
              notes.push(`El perfil usaba «${previous}», que no está en este archivo.`)
            }
            if (column && column !== previous && !inFile) notes.push(`La columna «${column}» no está en este archivo.`)
            return (
              <tr key={field}>
                <th scope="row"><label htmlFor={`column-${field}`}>{label}</label></th>
                <td>
                  <span className="column-choice">
                    <select id={`column-${field}`} className="select" value={inFile ? column : ''}
                            onChange={(e) => onChoose(field, e.target.value)}>
                      <option value="">Sin asignar</option>
                      {columns.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select>
                    {suggested && inFile && <span className="tag tag-suggested">Sugerida</span>}
                  </span>
                </td>
                <td className="small">
                  {inFile && <span className="muted">{examples(inspection, column)}</span>}
                  {notes.map((note) => <span key={note} className="column-note">{note}</span>)}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

/** «Ejemplos: Ana, Luis»: hasta tres valores distintos de las filas de muestra. */
function examples(inspection: Inspection, column: string): string {
  const index = inspection.columns.indexOf(column)
  const values = [...new Set(inspection.sample_rows.map((row) => row[index]).filter((v) => v))].slice(0, 3)
  return values.length ? `Ejemplos: ${values.join(', ')}` : 'Vacía en las primeras filas'
}

function initialChoices(definition: Definition, detected: Inspection, profileId: string): InspectChoices {
  // Si el perfil podía leer el archivo, se parte de su lectura; si no, de la detectada.
  const readable = !detected.profiles.find((p) => p.id === profileId)?.problem
  const start = readable
    ? {
        encoding: definition.encoding ?? 'utf-8', csv_delimiter: definition.csv_delimiter ?? ',',
        skip_rows: definition.skip_rows ?? 0, sheet_name: definition.sheet_name ?? detected.reading.sheet_name,
      }
    : detected.reading
  return detected.format === 'xlsx'
    ? { sheet_name: start.sheet_name ?? null, skip_rows: start.skip_rows ?? 0 }
    : { encoding: start.encoding, csv_delimiter: start.csv_delimiter, skip_rows: start.skip_rows ?? 0 }
}

function initialMapping(definition: Definition, inspection: Inspection): Mapping {
  const mapping: Mapping = {}
  for (const field of FIELDS) {
    const column = definition.columns[field] ?? null
    const suggestion = inspection.suggestions[field]
    // Una columna del perfil que falta se sustituye por la sugerida, si hay una.
    mapping[field] = column !== null && !inspection.columns.includes(column) && suggestion
      ? { column: suggestion, suggested: true }
      : { column, suggested: false }
  }
  return mapping
}

function fileKey(file: File): string {
  return `${file.name}:${file.size}:${file.lastModified}`
}
