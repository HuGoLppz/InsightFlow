/**
 * Los perfiles de importación de la empresa: borrar los que nadie usó y archivar o
 * recuperar los demás (D63). Se crean y corrigen en «Importar», con un archivo delante.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useApi } from '../../api/context'
import type { Company, ProfileSummary } from '../../api/types'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'

type Action = { kind: 'delete' | 'archive' | 'restore', profile: ProfileSummary }

const DONE = {
  delete: (name: string) => `Perfil «${name}» borrado.`,
  archive: (name: string) => `Perfil «${name}» archivado: ya no se ofrece al importar.`,
  restore: (name: string) => `Perfil «${name}» recuperado: vuelve a ofrecerse al importar.`,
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

  return (
    <section className="card settings stack" aria-labelledby="profiles-title">
      <div>
        <h2 id="profiles-title" className="card-title">Perfiles de importación</h2>
        <p className="muted small">
          Se crean y se corrigen al importar un archivo. Uno que ya se usó no se borra, se archiva: deja de
          ofrecerse y las cargas hechas con él no cambian.
        </p>
      </div>
      {profiles.isPending && <p className="muted">Cargando los perfiles…</p>}
      <ErrorMessage error={profiles.error} />
      {profiles.data?.length === 0 && <p className="muted small">La empresa aún no tiene perfiles.</p>}
      {profiles.data && profiles.data.length > 0 && (
        <ul className="settings-list">
          {profiles.data.map((profile) => (
            <li key={profile.id} aria-label={profile.name}>
              <span className="settings-list-name">{profile.name}</span>
              {profile.archived_at && <span className="badge">Archivado</span>}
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
      {act.isSuccess && (
        <p role="status" className="notice">{DONE[act.variables.kind](act.variables.profile.name)}</p>
      )}
      {!deleting && <ErrorMessage error={act.error} />}
      {deleting && (
        <ConfirmDialog title={`¿Borrar el perfil «${deleting.name}»?`} confirmLabel="Borrar el perfil"
                       busy={act.isPending} error={act.error} onCancel={() => setDeleting(null)}
                       onConfirm={() => act.mutate({ kind: 'delete', profile: deleting })}>
          <p>Ninguna carga lo ha usado. No se puede deshacer.</p>
        </ConfirmDialog>
      )}
    </section>
  )
}

function ProfileButton({ profile, disabled, onAct }: {
  profile: ProfileSummary, disabled: boolean, onAct: (kind: Action['kind']) => void,
}) {
  const [kind, label]: [Action['kind'], string] = !profile.in_use
    ? ['delete', 'Borrar']
    : profile.archived_at ? ['restore', 'Recuperar'] : ['archive', 'Archivar']
  return (
    <button type="button" className="btn btn-ghost btn-sm" disabled={disabled}
            aria-label={`${label} el perfil ${profile.name}`} onClick={() => onAct(kind)}>
      {label}
    </button>
  )
}
