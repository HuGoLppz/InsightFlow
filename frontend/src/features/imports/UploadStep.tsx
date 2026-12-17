/** Paso 2: subir el archivo. La API lo guarda y deja la carga en cola (T9). */

import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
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
  const alreadyImported = upload.error instanceof ApiError
    && upload.error.status === 409 && Boolean(upload.error.body?.previous_batch_id)

  function submit(event: FormEvent) {
    event.preventDefault()
    if (file) upload.mutate(false)
  }

  return (
    <>
      <h3>Paso 2: archivo</h3>
      <p>
        Perfil: {profile.name}{' '}
        <button type="button" onClick={onChangeProfile}>Cambiar de perfil</button>
      </p>
      <form onSubmit={submit}>
        <p>
          <label htmlFor="import-file">Archivo CSV o Excel</label>{' '}
          {/* Sin `required`: el botón ya está desactivado hasta elegir un archivo. */}
          <input id="import-file" type="file" accept=".csv,.xlsx"
                 onChange={(e) => { setFile(e.target.files?.[0] ?? null); upload.reset() }} />
        </p>
        <button type="submit" disabled={!file || upload.isPending}>Subir archivo</button>
        {upload.isPending && <p>Subiendo el archivo…</p>}
      </form>
      <ErrorMessage error={upload.error} />
      {alreadyImported && (
        <button type="button" disabled={upload.isPending} onClick={() => upload.mutate(true)}>
          Importarlo de todas formas
        </button>
      )}
    </>
  )
}
