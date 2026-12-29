/**
 * Paso 2: qué trae el archivo (InsightFlow.md §6.3, D133).
 *
 * La API ya ha comprobado cada perfil de la empresa con este archivo (T36). Si uno encaja, se
 * dice qué ventas trae y se importa con un botón. Si no, se pregunta de qué programa viene o
 * qué es cada columna. Al importar, la carga queda en cola (T9) y se revisa en su página (T29).
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import { ApiError } from '../../api/client'
import type { Company, Inspection, ProfileDefinition, ProfileFit, ProfileTemplate } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { canManageProfiles } from '../../permissions'
import { almostFits, describeFile, misfitReason } from './describe'
import { FileOverview } from './FileOverview'
import { ProgramList } from './ProgramList'
import { t } from '../../i18n'

type Props = {
  company: Company
  file: File
  inspection: Inspection
  /** El perfil que se marca de entrada, si viene de «Importar otro archivo». */
  preselectedId?: string | null
  onUploaded: (batchId: string) => void
  onChangeFile: () => void
  /** Abre el editor de un perfil que no encaja (D40), con la lectura actual del archivo. */
  onCorrect: (profileId: string, inspection: Inspection) => void
  /** Abre el editor de un perfil nuevo para este archivo. */
  onCreateNew: (inspection: Inspection) => void
}

export function ProfileStep({ company, file, inspection: initial, preselectedId = null, onUploaded,
                              onChangeFile, onCorrect, onCreateNew }: Props) {
  const api = useApi()
  const [inspection, setInspection] = useState(initial)
  // Al crear un perfil desde una plantilla, ese es el que se marca si encaja.
  const [wantedId, setWantedId] = useState(preselectedId)

  const fits = inspection.profiles.filter((p) => p.fits)
  const misfits = inspection.profiles.filter((p) => !p.fits)
  // Se marca el perfil pedido si encaja; si no, el único que encaja. Con varios,
  // ninguno: el usuario elige.
  const initialId = fits.find((p) => p.id === wantedId)?.id ?? (fits.length === 1 ? fits[0].id : null)

  const queryClient = useQueryClient()
  /** Plantilla → el perfil que ya se ha creado con ella en este paso. */
  const [created, setCreated] = useState<Record<string, string | undefined>>({})
  const createFromTemplate = useMutation({
    // La definición de la plantilla se envía tal cual: la API la valida con las
    // mismas reglas que usará al importar. Después se vuelve a leer el archivo
    // para saber si el perfil nuevo encaja.
    mutationFn: async (template: ProfileTemplate) => {
      // Si ya se creó y falló la lectura, al reintentar solo se repite la lectura.
      let id = created[template.key]
      if (id === undefined) {
        id = (await api.createProfile(company.id, template.definition as unknown as ProfileDefinition)).id
        setCreated((c) => ({ ...c, [template.key]: id }))
        void queryClient.invalidateQueries({ queryKey: ['profiles', company.id] })
      }
      return { id, inspection: await api.inspectImport(company.id, file) }
    },
    onSuccess: (result) => {
      setWantedId(result.id)
      setInspection(result.inspection)
    },
  })

  // Una plantilla ya creada como perfil no se ofrece otra vez: tendría el mismo
  // nombre, y la API no admite dos perfiles con el mismo nombre en una empresa.
  const usedNames = new Set(inspection.profiles.map((p) => p.name))
  // Un analista que importa usa los perfiles que hay; no los crea ni los corrige (D48).
  const manages = canManageProfiles(company)

  const columns = () => onCreateNew(inspection)
  const programs = manages && (
    <>
      <ProgramList company={company} fits={inspection.templates}
                   available={(template) => !usedNames.has(template.definition.name)}
                   pending={createFromTemplate.isPending}
                   onCreate={(template) => createFromTemplate.mutate(template)} onColumns={columns} />
      <ErrorMessage error={createFromTemplate.error} />
      {createFromTemplate.isError && created[createFromTemplate.variables.key] && (
        <p className="notice">
          {t('El perfil ya está creado, pero falta volver a leer el archivo con él: pulsa el botón otra vez.')}
        </p>
      )}
    </>
  )
  const changed = misfits.length > 0 && (
    <Misfits profiles={misfits} onCorrect={manages ? (id) => onCorrect(id, inspection) : null} />
  )

  return (
    <div className="stack">
      <p className="file-line">
        <span>
          <strong>{file.name}</strong>
          <span className="muted">{describeFile(inspection)}</span>
        </span>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onChangeFile}>
          {t('Cambiar de archivo')}
        </button>
      </p>
      {fits.length > 0 ? (
        <>
          {/* La clave vuelve a montar el formulario si cambia el perfil que se marca. */}
          <UploadForm key={`${initialId}-${fits.length}`} company={company} file={file} fits={fits}
                      initialId={initialId} onUploaded={onUploaded}
                      onCorrect={manages ? (id) => onCorrect(id, inspection) : null} />
          {(manages || misfits.length > 0) && (
            <details className="disclosure">
              <summary>{t('¿Es otra cosa?')}</summary>
              <div className="stack">{programs}{changed}</div>
            </details>
          )}
        </>
      ) : (
        <section className="stack" aria-labelledby="import-unknown">
          <h2 id="import-unknown">{manages ? t('¿De qué programa viene?') : t('Este archivo aún no se puede leer')}</h2>
          {!manages && (
            <p className="notice">
              {t('Es la primera vez que llega uno así. Pide al propietario o a un administrador que lo importe: dirá qué es cada columna, y después podrás importar tú los siguientes.')}
            </p>
          )}
          {programs}
          {changed}
        </section>
      )}
    </div>
  )
}

function UploadForm({ company, file, fits, initialId, onUploaded, onCorrect }: {
  company: Company, file: File, fits: ProfileFit[], initialId: string | null,
  onUploaded: (batchId: string) => void,
  /** Para leer también una columna que el perfil no usaba, como la categoría o la región. */
  onCorrect: ((profileId: string) => void) | null,
}) {
  const api = useApi()
  const [chosenId, setChosenId] = useState(initialId)
  const upload = useMutation({
    mutationFn: (allowDuplicateFile: boolean) =>
      api.uploadImport(company.id, { file, profileId: chosenId!, allowDuplicateFile }),
    onSuccess: (batch) => onUploaded(batch.id),
  })

  // D4: el mismo archivo ya está en otra carga activa. No es un error del archivo;
  // el usuario decide si lo importa otra vez.
  const previousBatchId = upload.error instanceof ApiError && upload.error.status === 409
    ? upload.error.body?.previous_batch_id as string | undefined
    : undefined

  function submit(event: FormEvent) {
    event.preventDefault()
    if (chosenId) upload.mutate(false)
  }

  return (
    <form onSubmit={submit} className="stack">
      {fits.length === 1
        ? <h2>{t('Lo reconocemos: «{name}»', { name: fits[0].name })}</h2>
        : (
          <fieldset className="choice-list">
            <legend><h2>{t('Se puede leer de varias formas. ¿Cuál es?')}</h2></legend>
            {fits.map((profile) => (
              <label key={profile.id} className="choice">
                <input type="radio" name="profile" value={profile.id}
                       checked={chosenId === profile.id}
                       onChange={() => { setChosenId(profile.id); upload.reset() }} />
                <span className="choice-name">{profile.name}</span>
              </label>
            ))}
          </fieldset>
        )}
      {chosenId && <FileOverview company={company} file={file} profileId={chosenId} />}
      <div className="row">
        <button type="submit" className="btn btn-primary" disabled={!chosenId || upload.isPending}>
          {t('Importar estas ventas')}
        </button>
        {onCorrect && (
          <button type="button" className="btn btn-ghost" disabled={!chosenId || upload.isPending}
                  onClick={() => onCorrect(chosenId!)}>
            {t('Cambiar sus columnas')}
          </button>
        )}
        {upload.isPending && <span className="muted" role="status">{t('Subiendo el archivo…')}</span>}
      </div>
      <p className="muted">{t('Después podrás revisarlo. No cuenta en tus cifras hasta que lo confirmes.')}</p>
      <ErrorMessage error={upload.error} />
      {previousBatchId && (
        <div className="row">
          <button type="button" className="btn btn-secondary" disabled={upload.isPending}
                  onClick={() => upload.mutate(true)}>
            {t('Importarlo de todas formas')}
          </button>
          <Link to={`/empresas/${company.id}/datos/cargas/${previousBatchId}`}>{t('Ver la carga anterior')}</Link>
        </div>
      )}
    </form>
  )
}

function Misfits({ profiles, onCorrect }: {
  profiles: ProfileFit[],
  /** Sin él, se dice por qué no encaja cada perfil, pero no se ofrece corregirlo. */
  onCorrect: ((profileId: string) => void) | null,
}) {
  return (
    <details className="disclosure" open={profiles.some(almostFits) || undefined}>
      <summary>{t('¿Es uno que ya importabas y ha cambiado?')}</summary>
      <ul className="misfit-list">
        {profiles.map((profile) => (
          <li key={profile.id} aria-label={profile.name}>
            <span>
              <strong>{profile.name}</strong>
              <span className="muted">{misfitReason(profile)}</span>
            </span>
            {onCorrect && (
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => onCorrect(profile.id)}>
                {t('Corregir el perfil')}
              </button>
            )}
          </li>
        ))}
      </ul>
    </details>
  )
}
