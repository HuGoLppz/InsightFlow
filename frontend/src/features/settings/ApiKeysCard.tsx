/**
 * Claves para que otro programa suba archivos sin entrar en InsightFlow (D93). Las crean y las
 * revocan el propietario y los administradores. La clave se enseña una sola vez.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { ApiKey, Company } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { CopyField } from '../../components/CopyField'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SegmentedField } from '../../components/SegmentedField'
import { SplitCard } from '../../components/SplitCard'
import { formatDateTime } from '../../format'
import { t } from '../../i18n'

export function ApiKeysCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const queryKey = ['api-keys', company.id]
  const keys = useQuery({ queryKey, queryFn: () => api.listApiKeys(company.id) })
  const profiles = useQuery({ queryKey: ['profiles', company.id], queryFn: () => api.listProfiles(company.id) })
  const usable = (profiles.data ?? []).filter((p) => !p.archived_at)
  const [name, setName] = useState('')
  const [chosen, setChosen] = useState('')
  const [kind, setKind] = useState<ApiKey['kind']>('sales')
  const profileId = chosen || usable[0]?.id || ''
  const [revoking, setRevoking] = useState<ApiKey | null>(null)

  const create = useMutation({
    mutationFn: () => api.createApiKey(company.id, { name, kind, profile_id: kind === 'sales' ? profileId : null }),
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
    <SplitCard titleId="api-keys-title" title={t('Subida automática')}
               description={t('Una clave permite que un programa de tu equipo suba los archivos solo. Las ventas quedan pendientes de revisar, salvo que su perfil confirme solas las cargas limpias. La clave no puede ver nada.')}>
      <div className="stack">
        {keys.isPending && <Loading text={t('Cargando las claves…')} />}
        <ErrorMessage error={keys.error} />
        {keys.data?.length === 0 && <p className="muted small">{t('Todavía no hay ninguna clave.')}</p>}
        {keys.data && keys.data.length > 0 && (
          <ul className="settings-list">
            {keys.data.map((key) => (
              <li key={key.id} aria-label={key.name}>
                <span className="settings-list-name">
                  {key.name}
                  <span className="muted small settings-list-detail">
                    {key.kind === 'stock' ? t('Existencias') : t('Perfil «{name}»', { name: key.profile_name ?? '' })} ·{' '}
                    {key.last_used_at
                      ? t('último uso: {date}', { date: formatDateTime(key.last_used_at, company.timezone) })
                      : t('sin usar')}
                  </span>
                  {key.status === 'without_owner' && (
                    <span className="muted small settings-list-detail">
                      {t('Ya no funciona: quien la creó no puede gestionar la empresa. Crea otra.')}
                    </span>
                  )}
                </span>
                {key.status === 'revoked' && <span className="badge">{t('Revocada')}</span>}
                {key.status === 'without_owner' && <span className="badge badge-warn">{t('Sin efecto')}</span>}
                {key.status !== 'revoked' && (
                  <button type="button" className="btn btn-secondary btn-sm" aria-label={t('Revocar «{name}»', { name: key.name })}
                          onClick={() => { revoke.reset(); setRevoking(key) }}>
                    {t('Revocar')}
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}

        {create.data && (
          <div role="status" className="notice stack">
            <p>{t('Copia la clave ahora: no se volverá a enseñar.')}</p>
            <CopyField label={t('Clave nueva')} value={create.data.key} />
            <CopyField label={t('Dirección de subida')} value={api.uploadUrl(company.id, create.data.kind)} />
          </div>
        )}

        <form onSubmit={submit} className="stack">
          <div className="field">
            <label htmlFor="api-key-name">{t('Nombre de la clave')}</label>
            <input id="api-key-name" className="input" value={name} required maxLength={100}
                   placeholder={t('Ordenador de la tienda')} onChange={(e) => setName(e.target.value)} />
          </div>
          <SegmentedField label={t('Qué sube')} value={kind} onChange={setKind}
                          options={[{ id: 'sales', label: t('Ventas') }, { id: 'stock', label: t('Existencias') }]} />
          {kind === 'stock'
            ? <p className="muted small">{t('Se leen con las columnas del último archivo de existencias que subiste a mano: sube antes uno.')}</p>
            : profiles.data && usable.length === 0
              ? <p className="muted small">{t('Para crear una clave de ventas hace falta un perfil: se crea al importar un archivo.')}</p>
              : (
                <div className="field">
                  <label htmlFor="api-key-profile">{t('Perfil con el que se leen sus archivos')}</label>
                  <select id="api-key-profile" className="select" value={profileId}
                          onChange={(e) => setChosen(e.target.value)}>
                    {usable.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                  </select>
                </div>
              )}
          <ErrorMessage error={create.error} />
          <div>
            <button type="submit" className="btn btn-primary"
                    disabled={!name.trim() || (kind === 'sales' && !profileId) || create.isPending}>
              {t('Crear la clave')}
            </button>
          </div>
        </form>
      </div>
      {revoking && (
        <ConfirmDialog title={t('¿Revocar la clave «{name}»?', { name: revoking.name })} confirmLabel={t('Revocar la clave')}
                       busy={revoke.isPending} error={revoke.error} onCancel={() => setRevoking(null)}
                       onConfirm={() => revoke.mutate(revoking)}>
          <p>{t('El programa que la usa dejará de poder subir archivos. No se puede deshacer.')}</p>
        </ConfirmDialog>
      )}
    </SplitCard>
  )
}
