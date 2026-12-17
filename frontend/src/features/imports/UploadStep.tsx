/** Paso 2: subir el archivo. La API lo guarda y deja la carga en cola (T9). */

import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import { ApiError } from '../../api/client'
import type { Company } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import type { ChosenProfile } from './ProfileStep'

type Props = {
  company: Company
  profile: ChosenProfile
  onUploaded: (batchId: string) => void
  onChangeProfile: () => void
}

export function UploadStep({ company, profile, onUploaded, onChangeProfile }: Props) {
  const api = useApi()
  const [file, setFile] = useState<File | null>(null)

  const upload = useMutation({
    mutationFn: (allowDuplicateFile: boolean) =>
      api.uploadImport(company.id, { file: file!, profileId: profile.id, allowDuplicateFile }),
    onSuccess: (batch) => onUploaded(batch.id),
  })

  // D4: el mismo archivo ya está en otra carga activa. No es un error del archivo;
  // el usuario decide si lo importa otra vez.
  const previousBatchId = upload.error instanceof ApiError && upload.error.status === 409
    ? upload.error.body?.previous_batch_id as string | undefined
    : undefined
  const alreadyImported = Boolean(previousBatchId)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (file) upload.mutate(false)
  }

  return (
    <div className="card stack">
      <div className="row step-head">
        <h2>Archivo de ventas</h2>
        <span className="profile-chip">
          <span>Perfil: {profile.name}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onChangeProfile}>
            Cambiar de perfil
          </button>
        </span>
      </div>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="import-file">Archivo CSV o Excel</label>
          {/* Sin `required`: el botón ya está desactivado hasta elegir un archivo. */}
          <input id="import-file" type="file" accept=".csv,.xlsx" className="input file-input"
                 onChange={(e) => { setFile(e.target.files?.[0] ?? null); upload.reset() }} />
          <span className="field-hint">El archivo se guarda tal cual y se procesa en segundo plano.</span>
        </div>
        <div className="row">
          <button type="submit" className="btn btn-primary" disabled={!file || upload.isPending}>
            Subir archivo
          </button>
          {upload.isPending && <span className="muted">Subiendo el archivo…</span>}
        </div>
      </form>
      <ErrorMessage error={upload.error} />
      {alreadyImported && (
        <div className="row">
          <button type="button" className="btn btn-secondary" disabled={upload.isPending}
                  onClick={() => upload.mutate(true)}>
            Importarlo de todas formas
          </button>
          <Link to={`/empresas/${company.id}/cargas/${previousBatchId}`}>Ver la carga anterior</Link>
        </div>
      )}
    </div>
  )
}
