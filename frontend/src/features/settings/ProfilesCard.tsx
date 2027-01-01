/**
 * Los perfiles de importación de la empresa: borrar los que nadie usó y archivar o
 * recuperar los demás (D63). Se crean y corrigen en «Importar», con un archivo delante.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { Company, ProfileSummary } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { t } from '../../i18n'

type Action = { kind: 'delete' | 'archive' | 'restore', profile: ProfileSummary }

const DONE = {
  delete: (name: string) => t('Perfil «{name}» borrado.', { name }),
  archive: (name: string) => t('Perfil «{name}» archivado: ya no se ofrece al importar.', { name }),
  restore: (name: string) => t('Perfil «{name}» recuperado: vuelve a ofrecerse al importar.', { name }),
}

export function ProfilesCard({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const key = ['profiles', company.id]
  const profiles = useQuery({ queryKey: key, queryFn: () => api.listProfiles(company.id) })
  const [deleting, setDeleting] = useState<ProfileSummary | null>(null)

  const act = useMutation({
    mutationFn: async ({ kind, profile }: Action) => {
      if (kind === 'delete') await api.deleteProfile(company.id, profile.id)
      else if (kind === 'archive') await api.archiveProfile(company.id, profile.id)
      else await api.restoreProfile(company.id, profile.id)
    },
    onSuccess: () => setDeleting(null),
    // También si falla: alguien pudo usar el perfil mientras tanto.
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  })

  const auto = useMutation({
    mutationFn: ({ profile, enabled }: { profile: ProfileSummary, enabled: boolean }) =>
      api.setAutoConfirm(company.id, profile.id, enabled),
    onSettled: () => queryClient.invalidateQueries({ queryKey: key }),
  })

  return (
    <SplitCard titleId="profiles-title" title={t('Perfiles de importación')}
               description={t('Se crean y se corrigen al importar un archivo. Uno que ya se usó no se borra, se archiva: deja de ofrecerse y las cargas hechas con él no cambian.')}>
      {profiles.isPending && <Loading shape="rows" text={t('Cargando los perfiles…')} />}
      <ErrorMessage error={profiles.error} />
      {profiles.data?.length === 0 && <p className="muted small">{t('La empresa aún no tiene perfiles.')}</p>}
      {profiles.data && profiles.data.length > 0 && (
        <ul className="settings-list">
          {profiles.data.map((profile) => (
            <li key={profile.id} aria-label={profile.name}>
              <span className="settings-list-name">{profile.name}</span>
              {!profile.archived_at && (
                <label className="profile-auto">
                  <input type="checkbox" checked={profile.auto_confirm} disabled={auto.isPending}
                         aria-label={t('Confirmar solas las cargas de {name}', { name: profile.name })}
                         onChange={(e) => auto.mutate({ profile, enabled: e.target.checked })} />
                  <span>{t('Confirmar solas')}</span>
                </label>
              )}
              {profile.archived_at && <span className="badge">{t('Archivado')}</span>}
              <ProfileButton profile={profile} disabled={act.isPending}
                             onAct={(kind) => {
                               act.reset()
                               if (kind === 'delete') setDeleting(profile)
                               else act.mutate({ kind, profile })
                             }} />
            </li>
          ))}
        </ul>
      )}
      {profiles.data?.some((profile) => !profile.archived_at) && (
        <p className="muted small">
          {t('«Confirmar solas»: una carga sin errores y parecida a las anteriores cuenta sin que nadie la revise, y sin las líneas que ya estaban en otra. La primera de cada perfil, y cualquiera que se salga de lo normal, te espera en «Cargas».')}
        </p>
      )}
      {auto.isSuccess && (
        <p role="status" className="notice">
          {auto.variables.enabled
            ? t('Las cargas de «{name}» se confirmarán solas.', { name: auto.variables.profile.name })
            : t('Las cargas de «{name}» esperarán a que alguien las confirme.', { name: auto.variables.profile.name })}
        </p>
      )}
      <ErrorMessage error={auto.error} />
      {act.isSuccess && (
        <p role="status" className="notice">{DONE[act.variables.kind](act.variables.profile.name)}</p>
      )}
      {!deleting && <ErrorMessage error={act.error} />}
      {deleting && (
        <ConfirmDialog title={t('¿Borrar el perfil «{name}»?', { name: deleting.name })} confirmLabel={t('Borrar el perfil')}
                       busy={act.isPending} error={act.error} onCancel={() => setDeleting(null)}
                       onConfirm={() => act.mutate({ kind: 'delete', profile: deleting })}>
          <p>{t('Ninguna carga lo ha usado. No se puede deshacer.')}</p>
        </ConfirmDialog>
      )}
    </SplitCard>
  )
}

function ProfileButton({ profile, disabled, onAct }: {
  profile: ProfileSummary, disabled: boolean, onAct: (kind: Action['kind']) => void,
}) {
  const [kind, label, aria]: [Action['kind'], string, string] = !profile.in_use
    ? ['delete', t('Borrar'), t('Borrar el perfil {name}', { name: profile.name })]
    : profile.archived_at
      ? ['restore', t('Recuperar'), t('Recuperar el perfil {name}', { name: profile.name })]
      : ['archive', t('Archivar'), t('Archivar el perfil {name}', { name: profile.name })]
  return (
    <button type="button" className="btn btn-ghost btn-sm" disabled={disabled}
            aria-label={aria} onClick={() => onAct(kind)}>
      {label}
    </button>
  )
}
