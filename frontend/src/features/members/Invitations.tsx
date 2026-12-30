/**
 * Invitar a una persona a la empresa (D44): solo el propietario.
 *
 * La invitación es un enlace de un solo uso, que caduca en 7 días. Se envía por correo
 * si la instalación lo tiene configurado (D59); además se enseña, por si el correo no
 * llega o no lo hay. El enlace solo se ve al crearlo, porque
 * la API no guarda el token, solo su huella. El token va detrás de «#»: esa parte
 * de la dirección nunca sale del navegador, así que no queda en ningún registro.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import type { Company, CreatedInvitation, Invitation, Role } from '../../api/types'
import { Loading } from '../../components/Loading'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { formatDateTime } from '../../format'
import { ROLE_LABELS, ROLE_NOTES } from '../../labels'
import { trialEnded } from '../../permissions'
import { t, tx } from '../../i18n'

const ROLES: Role[] = ['reader', 'analyst', 'admin', 'owner']

/** El enlace que abre la página para aceptar la invitación. */
function invitationLink(token: string): string {
  return `${window.location.origin}/invitacion#${token}`
}

export function Invitations({ company, onDone }: { company: Company, onDone: (text: string | null) => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const key = ['invitations', company.id]
  const pending = useQuery({ queryKey: key, queryFn: () => api.listInvitations(company.id) })
  const [email, setEmail] = useState('')
  // Por defecto, el rol con menos permisos: subirlo es una decisión.
  const [role, setRole] = useState<Role>('reader')
  const [created, setCreated] = useState<CreatedInvitation | null>(null)

  const invite = useMutation({
    mutationFn: () => api.createInvitation(company.id, email, role),
    onMutate: () => { onDone(null); setCreated(null) },
    onSuccess: (invitation) => {
      setCreated(invitation)
      setEmail('')
      void queryClient.invalidateQueries({ queryKey: key })
    },
  })

  const revoke = useMutation({
    mutationFn: (invitation: Invitation) => api.revokeInvitation(company.id, invitation.id),
    onMutate: () => onDone(null),
    onSuccess: (_, invitation) => {
      onDone(t('Invitación a {email} revocada: su enlace ya no sirve.', { email: invitation.email }))
      if (created?.id === invitation.id) setCreated(null)
      void queryClient.invalidateQueries({ queryKey: key })
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    invite.mutate()
  }

  // Al acabar la prueba (D94) no se invita, pero las pendientes se pueden revocar.
  if (trialEnded(company)) {
    return (
      <SplitCard titleId="invite-title" title={t('Invitaciones')}
                 description={t('La prueba ha terminado: ya no se puede invitar a nadie. Las pendientes se pueden revocar.')}>
        <PendingInvitations pending={pending} timezone={company.timezone}
                            revoking={revoke.isPending} onRevoke={(i) => revoke.mutate(i)} />
        <ErrorMessage error={revoke.error} />
      </SplitCard>
    )
  }
  return (
    <SplitCard titleId="invite-title" title={t('Invitar a una persona')}
               description={t('Recibe un enlace por correo; también lo verás aquí. Al abrirlo, crea su cuenta o entra con la que ya tiene. Caduca en 7 días; si vuelves a invitar al mismo email, el anterior deja de servir.')}>
      <form className="stack" aria-labelledby="invite-title" onSubmit={submit}>
        <div className="invite-fields">
          <div className="field">
            <label htmlFor="invite-email">{t('Email')}</label>
            <input id="invite-email" type="email" className="input" required autoComplete="off"
                   value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="field">
            <label htmlFor="invite-role">{t('Rol')}</label>
            <select id="invite-role" className="select" value={role} aria-describedby="invite-role-note"
                    onChange={(e) => setRole(e.target.value as Role)}>
              {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
            </select>
          </div>
          <button type="submit" className="btn btn-primary" disabled={invite.isPending}>{t('Invitar')}</button>
        </div>
        <p id="invite-role-note" className="field-hint">{ROLE_LABELS[role]}: {ROLE_NOTES[role].charAt(0).toLocaleLowerCase() + ROLE_NOTES[role].slice(1)}</p>
        <ErrorMessage error={invite.error} />
      </form>

      {created && <CreatedLink invitation={created} timezone={company.timezone} />}

      <PendingInvitations pending={pending} timezone={company.timezone}
                          revoking={revoke.isPending} onRevoke={(i) => revoke.mutate(i)} />
      <ErrorMessage error={revoke.error} />
    </SplitCard>
  )
}

function CreatedLink({ invitation, timezone }: { invitation: CreatedInvitation, timezone: string }) {
  const link = invitationLink(invitation.token)
  const input = useRef<HTMLInputElement>(null)
  const [copy, setCopy] = useState<'copied' | 'failed' | null>(null)

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(link)
      setCopy('copied')
    } catch {
      input.current?.select()
      setCopy('failed')
    }
  }

  return (
    <div className="notice stack created-link">
      <p>
        <DeliveryText invitation={invitation} />{' '}
        {t('Entrará como {role}. Caduca el {date}.', {
          role: ROLE_LABELS[invitation.role], date: formatDateTime(invitation.expires_at, timezone),
        })}
      </p>
      <div className="row">
        <input ref={input} className="input" readOnly aria-label={t('Enlace de la invitación')} value={link}
               onFocus={(e) => e.target.select()} />
        <button type="button" className="btn" onClick={() => void copyLink()}>{t('Copiar enlace')}</button>
      </div>
      {copy && (
        <p role="status" className="small">
          {copy === 'copied' ? t('Enlace copiado.') : t('No se pudo copiar: está seleccionado, cópialo a mano.')}
        </p>
      )}
      <p className="small muted">
        {t('Solo se muestra ahora: si lo pierdes, vuelve a invitarle y se creará otro.')}
      </p>
    </div>
  )
}

/** Si el correo salió o si el propietario tiene que entregar el enlace (D59). */
function DeliveryText({ invitation }: { invitation: CreatedInvitation }) {
  const email = <strong>{invitation.email}</strong>
  if (invitation.email_status === 'sent') {
    return <>{tx('Correo enviado a {email}. Si no le llega, dale tú este enlace.', { email })}</>
  }
  if (invitation.email_status === 'failed') {
    return <>{tx('No se ha podido enviar el correo. Envía este enlace a {email}.', { email })}</>
  }
  return <>{tx('Esta instalación no envía correos. Envía este enlace a {email}.', { email })}</>
}

function PendingInvitations({ pending, timezone, revoking, onRevoke }: {
  pending: ReturnType<typeof useQuery<Invitation[]>>
  timezone: string
  revoking: boolean
  onRevoke: (invitation: Invitation) => void
}) {
  if (pending.isPending) return <Loading text={t('Cargando invitaciones…')} />
  if (pending.isError) return <ErrorMessage error={pending.error} />
  if (pending.data.length === 0) return <p className="muted small">{t('No hay invitaciones pendientes.')}</p>

  return (
    <div className="table-wrap">
      <table className="table table-records">
        <caption className="visually-hidden">{t('Invitaciones pendientes')}</caption>
        <thead>
          <tr>
            <th scope="col">{t('Email')}</th>
            <th scope="col">{t('Rol')}</th>
            <th scope="col">{t('Invitada por')}</th>
            <th scope="col">{t('Caduca')}</th>
            <th scope="col"><span className="visually-hidden">{t('Acciones')}</span></th>
          </tr>
        </thead>
        <tbody>
          {pending.data.map((invitation) => (
            <tr key={invitation.id}>
              <td className="cell-title">{invitation.email}</td>
              <td className="cell-main">{ROLE_LABELS[invitation.role]}</td>
              <td className="muted" data-label={t('Invitada por')}>{invitation.invited_by_name ?? '—'}</td>
              <td className="muted" data-label={t('Caduca')}>
                {invitation.expired
                  ? <span className="badge badge-warn">{t('Caducada')}</span>
                  : formatDateTime(invitation.expires_at, timezone)}
              </td>
              <td className="cell-action">
                <button type="button" className="btn btn-ghost btn-sm" disabled={revoking}
                        aria-label={t('Revocar la invitación de {email}', { email: invitation.email })}
                        onClick={() => onRevoke(invitation)}>
                  {t('Revocar')}
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
