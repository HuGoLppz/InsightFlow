/**
 * Corregir un perfil que no encaja con el archivo (D40): cómo leerlo y qué columna
 * es cada campo, y sus opciones avanzadas (D70). El resto del perfil (formatos,
 * moneda, estados...) no cambia.
 *
 * Cada cambio de lectura vuelve a leer el archivo (T36), así que las columnas y los
 * ejemplos son siempre los de la lectura elegida. Las columnas sugeridas por su
 * nombre (D39) se marcan y hay que revisarlas antes de guardar.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { InspectChoices } from '../../api/client'
import type { Company, Inspection, Profile, ProfileDefinition } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { AdvancedSection } from './AdvancedSection'
import { advancedChanges, editProblems, readAdvanced, unusedPrefixes, type EditableDefinition } from './editAdvanced'
import { ColumnsSection, CostBasisGroup, ReviewSuggestions, type Mapping } from './editorParts'
import { FIELDS } from './fields'
import { missingCostBasis, type CostBasis } from './newProfile'
import { PreviewPanel } from './PreviewPanel'
import { readingOf, useFileColumns } from './useFileColumns'
import { t } from '../../i18n'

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
          <h2>{t('Corregir el perfil «{name}»', { name })}</h2>
          <p className="muted">
            {t('Indica cómo leer el archivo, qué columna es cada dato y, si hace falta, las opciones avanzadas. El resto del perfil no cambia, y las cargas ya hechas conservan su propia copia.')}
          </p>
        </div>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onCancel}>
          {t('Volver a los perfiles')}
        </button>
      </div>
      {profile.isPending && <Loading text={t('Cargando el perfil…')} />}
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
  currency?: string | null, timezone?: string, cost_basis?: CostBasis | null,
}
function EditorForm({ company, file, detected, profile, onSaved }: {
  company: Company, file: File, detected: Inspection, profile: Profile,
  onSaved: (profileId: string, inspection: Inspection) => void,
}) {
  const api = useApi()
  const queryClient = useQueryClient()
  const definition = profile.definition as unknown as Definition
  const excel = detected.format === 'xlsx'
  // Se parte de las columnas del perfil y, en las que faltan, de las sugerencias.
  const state = useFileColumns(company, file, () => initialChoices(definition, detected, profile.id),
                               (inspection) => initialMapping(definition, inspection))
  const [reviewed, setReviewed] = useState(false)
  const stored = definition as unknown as EditableDefinition
  const [start] = useState(() => readAdvanced(stored))
  const [advanced, setAdvanced] = useState(start.options)
  const [costBasis, setCostBasis] = useState(definition.cost_basis ?? null)
  const readsCost = 'cost_amount' in state.chosen
  const updated = {
    ...definition, ...readingOf(excel, state.choices), columns: state.chosen,
    ...(readsCost ? { cost_basis: costBasis } : {}),
    ...(state.mapping ? advancedChanges(stored, start, advanced, state.chosen) : {}),
  } as ProfileDefinition
  const unused = unusedPrefixes(stored, start, advanced)

  const save = useMutation({
    mutationFn: async () => {
      await api.updateProfile(company.id, profile.id, updated)
      return api.inspectImport(company.id, file)
    },
    onSuccess: (inspection) => {
      void queryClient.invalidateQueries({ queryKey: ['profile', company.id, profile.id] })
      void queryClient.invalidateQueries({ queryKey: ['profiles', company.id] })
      onSaved(profile.id, inspection)
    },
  })
  // Opcional al corregir: el resto del perfil ya se usaba.
  const preview = useMutation({ mutationFn: () => api.previewImport(company.id, file, updated) })

  const missing = [...state.missing]
  if (state.mapping && !state.chosen.currency && !definition.currency) {
    missing.push(t('Falta la columna de la moneda: el perfil no tiene una moneda fija.'))
  }
  if (readsCost && costBasis === null) missing.push(missingCostBasis())
  missing.push(...editProblems(start, advanced, state.chosen))
  const valid = state.loaded && missing.length === 0 && !state.absent
  const ready = valid && (!state.pendingSuggestions || reviewed)

  return (
    <form className="stack" onSubmit={(e) => { e.preventDefault(); if (ready) save.mutate() }}>
      <ColumnsSection state={state} excel={excel} sheets={detected.sheets} profileColumns={definition.columns} />
      {readsCost && <CostBasisGroup value={costBasis} onChange={setCostBasis} />}
      <AdvancedSection columns={state.chosen} value={advanced} onChange={setAdvanced}
                       references={start.wizard ? undefined : start.references} />
      {unused.length > 0 && (
        <p className="notice">
          {t('Las reglas de este perfil no miran el estado de los pedidos que empiezan por {prefixes}: se clasificarán igual que ahora. Pruébalo con el archivo antes de guardar.',
            { prefixes: unused.join(', ') })}
        </p>
      )}
      {missing.map((message) => <p key={message} className="notice">{message}</p>)}
      {state.pendingSuggestions && <ReviewSuggestions checked={reviewed} onChange={setReviewed} />}
      <div className="row">
        <button type="button" className="btn btn-secondary" disabled={!valid || preview.isPending}
                onClick={() => preview.mutate()}>
          {t('Probar con el archivo')}
        </button>
        <button type="submit" className="btn btn-primary" disabled={!ready || save.isPending}>
          {t('Guardar el perfil')}
        </button>
        {(save.isPending || preview.isPending) && (
          <span className="muted">{save.isPending ? t('Guardando…') : t('Probando…')}</span>
        )}
      </div>
      <ErrorMessage error={preview.error} />
      {preview.data && <PreviewPanel preview={preview.data} timeZone={definition.timezone ?? company.timezone} />}
      <ErrorMessage error={save.error} />
    </form>
  )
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

