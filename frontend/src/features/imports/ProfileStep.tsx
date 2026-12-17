/** Paso 1: el perfil que dice cómo leer el archivo (InsightFlow.md §6.3). */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, ProfileDefinition, ProfileTemplate } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'

export type ChosenProfile = { id: string, name: string }

type Props = {
  company: Company
  onChosen: (profile: ChosenProfile) => void
}

export function ProfileStep({ company, onChosen }: Props) {
  const api = useApi()
  const profiles = useQuery({
    queryKey: ['profiles', company.id],
    queryFn: () => api.listProfiles(company.id),
  })
  const templates = useQuery({ queryKey: ['profile-templates'], queryFn: api.listProfileTemplates })

  if (profiles.isPending || templates.isPending) return <p>Cargando perfiles…</p>
  if (profiles.isError) return <ErrorMessage error={profiles.error} />
  if (templates.isError) return <ErrorMessage error={templates.error} />

  // Una plantilla ya creada como perfil no se ofrece otra vez: tendría el mismo
  // nombre, y la API no admite dos perfiles con el mismo nombre en una empresa.
  const usedNames = new Set(profiles.data.map((p) => p.name))
  const available = templates.data.filter((t) => !usedNames.has(t.definition.name))

  return (
    <>
      <h3>Paso 1: perfil de importación</h3>
      <p>El perfil dice cómo leer el archivo: columnas, formatos, moneda y qué es una devolución.</p>
      {profiles.data.length === 0
        ? <p>La empresa aún no tiene perfiles. Crea uno desde una plantilla.</p>
        : <ChooseProfileForm profiles={profiles.data} onChosen={onChosen} />}
      <CreateFromTemplate company={company} templates={available} onCreated={onChosen} />
    </>
  )
}

function ChooseProfileForm({ profiles, onChosen }: {
  profiles: ChosenProfile[], onChosen: (profile: ChosenProfile) => void,
}) {
  const [chosenId, setChosenId] = useState<string | null>(null)
  const chosen = profiles.find((p) => p.id === chosenId)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (chosen) onChosen({ id: chosen.id, name: chosen.name })
  }

  return (
    <form onSubmit={submit}>
      <fieldset>
        <legend>Perfiles de la empresa</legend>
        {profiles.map((profile) => (
          <p key={profile.id}>
            <label>
              <input type="radio" name="profile" value={profile.id}
                     checked={chosenId === profile.id} onChange={() => setChosenId(profile.id)} />
              {' '}{profile.name}
            </label>
          </p>
        ))}
      </fieldset>
      <button type="submit" disabled={!chosen}>Usar este perfil</button>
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
    <section aria-labelledby="profile-templates">
      <h4 id="profile-templates">Crear un perfil desde una plantilla</h4>
      {templates.length === 0
        ? <p>La empresa ya tiene un perfil de cada plantilla incluida.</p>
        : (
          <ul>
            {templates.map((template) => (
              <li key={template.key}>
                <button type="button" disabled={create.isPending} onClick={() => create.mutate(template)}>
                  Crear el perfil «{template.definition.name}»
                </button>
                {template.definition.source_system && <> ({template.definition.source_system})</>}
              </li>
            ))}
          </ul>
        )}
      <ErrorMessage error={create.error} />
    </section>
  )
}
