/**
 * Claves para que otro programa suba archivos sin entrar en InsightFlow (D93). Las crean y las
 * revocan el propietario y los administradores. La clave se enseña una sola vez.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { ApiKey, Company } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { formatDateTime } from '../../format'

export function ApiKeysCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const queryKey = ['api-keys', company.id]
  const keys = useQuery({ queryKey, queryFn: () => api.listApiKeys(company.id) })
  const profiles = useQuery({ queryKey: ['profiles', company.id], queryFn: () => api.listProfiles(company.id) })
  const usable = (profiles.data ?? []).filter((p) => !p.archived_at)
  const [name, setName] = useState('')
  const [chosen, setChosen] = useState('')
  const profileId = chosen || usable[0]?.id || ''
  const [revoking, setRevoking] = useState<ApiKey | null>(null)

  const create = useMutation({
    mutationFn: () => api.createApiKey(company.id, { name, profile_id: profileId }),
    onSuccess: () => {
      setName('')
      void queryClient.invalidateQueries({ queryKey })
    },
  })
  const revoke = useMutation({
    mutationFn: (key: ApiKey) => api.revokeApiKey(company.id, key.id),
    onSuccess: () => {
      setRevoking(null)
      void queryClient.invalidateQueries({ queryKey })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    create.mutate()
  }

  return (
    <SplitCard titleId="api-keys-title" title="Subida automática"
               description={'Una clave permite que un programa de tu equipo suba los archivos solo. Las cargas '
                 + 'quedan pendientes de revisar. La clave no puede ver ni confirmar nada.'}>
      <div className="stack">
        {keys.isPending && <p className="muted">Cargando las claves…</p>}
        <ErrorMessage error={keys.error} />
        {keys.data?.length === 0 && <p className="muted small">Todavía no hay ninguna clave.</p>}
        {keys.data && keys.data.length > 0 && (
          <ul className="settings-list">
            {keys.data.map((key) => (
              <li key={key.id} aria-label={key.name}>
                <span className="settings-list-name">
                  {key.name}
                  <span className="muted small settings-list-detail">
                    Perfil «{key.profile_name}» ·{' '}
                    {key.last_used_at
                      ? `último uso: ${formatDateTime(key.last_used_at, company.timezone)}`
                      : 'sin usar'}
                  </span>
                  {key.status === 'without_owner' && (
                    <span className="muted small settings-list-detail">
                      Ya no funciona: quien la creó no puede gestionar la empresa. Crea otra.
                    </span>
                  )}
                </span>
                {key.status === 'revoked' && <span className="badge">Revocada</span>}
                {key.status === 'without_owner' && <span className="badge badge-warn">Sin efecto</span>}
                {key.status !== 'revoked' && (
                  <button type="button" className="btn btn-secondary btn-sm" aria-label={`Revocar «${key.name}»`}
                          onClick={() => { revoke.reset(); setRevoking(key) }}>
                    Revocar
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}

        {create.data && (
          <div role="status" className="notice stack">
            <p>Copia la clave ahora: no se volverá a enseñar.</p>
            <CopyField label="Clave nueva" value={create.data.key} />
            <CopyField label="Dirección de subida" value={api.uploadUrl(company.id)} />
          </div>
        )}

        {profiles.data && usable.length === 0
          ? <p className="muted small">Para crear una clave hace falta un perfil: se crea al importar un archivo.</p>
          : (
            <form onSubmit={submit} className="stack">
              <div className="field">
                <label htmlFor="api-key-name">Nombre de la clave</label>
                <input id="api-key-name" className="input" value={name} required maxLength={100}
                       placeholder="Ordenador de la tienda" onChange={(e) => setName(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="api-key-profile">Perfil con el que se leen sus archivos</label>
                <select id="api-key-profile" className="select" value={profileId}
                        onChange={(e) => setChosen(e.target.value)}>
                  {usable.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
              <ErrorMessage error={create.error} />
              <div>
                <button type="submit" className="btn btn-primary"
                        disabled={!name.trim() || !profileId || create.isPending}>
                  Crear la clave
                </button>
              </div>
            </form>
          )}
      </div>
      {revoking && (
        <ConfirmDialog title={`¿Revocar la clave «${revoking.name}»?`} confirmLabel="Revocar la clave"
                       busy={revoke.isPending} error={revoke.error} onCancel={() => setRevoking(null)}
                       onConfirm={() => revoke.mutate(revoking)}>
          <p>El programa que la usa dejará de poder subir archivos. No se puede deshacer.</p>
        </ConfirmDialog>
      )}
    </SplitCard>
  )
}

function CopyField({ label, value }: { label: string, value: string }) {
  const id = `copy-${label.replace(/\s/g, '-')}`
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input id={id} className="input" readOnly value={value} onFocus={(e) => e.target.select()} />
    </div>
  )
}
