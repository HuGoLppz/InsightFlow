/** Paso 1: el perfil que dice cómo leer el archivo (InsightFlow.md §6.3). */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, ProfileDefinition, ProfileTemplate } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'

export type ChosenProfile = { id: string, name: string }

type Props = {
  company: Company
  /** El perfil que se marca de entrada, si viene de «Importar otro archivo». */
  preselectedId?: string | null
  onChosen: (profile: ChosenProfile) => void
}

export function ProfileStep({ company, preselectedId = null, onChosen }: Props) {
  const api = useApi()
  const profiles = useQuery({
    queryKey: ['profiles', company.id],
    queryFn: () => api.listProfiles(company.id),
  })
  const templates = useQuery({ queryKey: ['profile-templates'], queryFn: api.listProfileTemplates })

  if (profiles.isPending || templates.isPending) return <p className="muted">Cargando perfiles…</p>
  if (profiles.isError) return <ErrorMessage error={profiles.error} />
  if (templates.isError) return <ErrorMessage error={templates.error} />

  // Una plantilla ya creada como perfil no se ofrece otra vez: tendría el mismo
  // nombre, y la API no admite dos perfiles con el mismo nombre en una empresa.
  const usedNames = new Set(profiles.data.map((p) => p.name))
  const available = templates.data.filter((t) => !usedNames.has(t.definition.name))

  return (
    <div className="card stack">
      <div>
        <h2>Perfil de importación</h2>
        <p className="muted">
          El perfil dice cómo leer el archivo: columnas, formatos, moneda y qué es una devolución.
        </p>
      </div>
      {profiles.data.length === 0
        ? <p className="notice">La empresa aún no tiene perfiles. Crea uno desde una plantilla.</p>
        : <ChooseProfileForm profiles={profiles.data} preselectedId={preselectedId} onChosen={onChosen} />}
      <CreateFromTemplate company={company} templates={available} onCreated={onChosen} />
    </div>
  )
}

function ChooseProfileForm({ profiles, preselectedId, onChosen }: {
  profiles: ChosenProfile[], preselectedId: string | null, onChosen: (profile: ChosenProfile) => void,
}) {
  const [chosenId, setChosenId] = useState<string | null>(preselectedId)
  const chosen = profiles.find((p) => p.id === chosenId)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (chosen) onChosen({ id: chosen.id, name: chosen.name })
  }

  return (
    <form onSubmit={submit} className="stack">
      <fieldset className="choice-list">
        <legend className="field-label">Perfiles de la empresa</legend>
        {profiles.map((profile) => (
          <label key={profile.id} className="choice">
            <input type="radio" name="profile" value={profile.id}
                   checked={chosenId === profile.id} onChange={() => setChosenId(profile.id)} />
            <span>{profile.name}</span>
          </label>
        ))}
      </fieldset>
      <div>
        <button type="submit" className="btn btn-primary" disabled={!chosen}>Usar este perfil</button>
      </div>
    </form>
  )
}

function CreateFromTemplate({ company, templates, onCreated }: {
  company: Company, templates: ProfileTemplate[], onCreated: (profile: ChosenProfile) => void,
}) {
  const api = useApi()
  const queryClient = useQueryClient()
  const create = useMutation({
    // La definición de la plantilla se envía tal cual: la API la valida con las
    // mismas reglas que usará al importar.
    mutationFn: (template: ProfileTemplate) =>
      api.createProfile(company.id, template.definition as unknown as ProfileDefinition),
    onSuccess: (profile) => {
      void queryClient.invalidateQueries({ queryKey: ['profiles', company.id] })
      onCreated({ id: profile.id, name: profile.name })
    },
  })

  return (
    <section aria-labelledby="profile-templates" className="stack templates">
      <h3 id="profile-templates">Crear un perfil desde una plantilla</h3>
      {templates.length === 0
        ? <p className="muted">La empresa ya tiene un perfil de cada plantilla incluida.</p>
        : (
          <ul className="template-list">
            {templates.map((template) => (
              <li key={template.key} className="template-item">
                <span className="template-text">
                  <span className="template-name">{template.definition.name}</span>
                  {template.definition.source_system
                    && <span className="muted small">{template.definition.source_system}</span>}
                </span>
                <button type="button" className="btn btn-secondary btn-sm" disabled={create.isPending}
                        onClick={() => create.mutate(template)}>
                  Crear el perfil «{template.definition.name}»
                </button>
              </li>
            ))}
          </ul>
        )}
      <ErrorMessage error={create.error} />
    </section>
  )
}
