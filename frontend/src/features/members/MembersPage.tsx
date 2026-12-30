/**
 * Miembros de una empresa (InsightFlow.md §5, D45 y D46).
 *
 * El propietario ve quién tiene acceso, cambia sus roles y quita a alguien.
 * Cualquier miembro puede salir de la empresa. Las reglas están en la API (que la
 * empresa nunca se quede sin propietario, quién puede hacer qué): aquí solo se
 * enseña lo que responde.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useApi } from '../../api/context'
import type { Company, Member, Role } from '../../api/types'
import { Loading } from '../../components/Loading'
import { PageHeader } from '../../components/PageHeader'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { formatDateTime } from '../../format'
import { ROLE_LABELS, ROLE_NOTES } from '../../labels'
import { canManageMembers, canViewActivity, trialEnded } from '../../permissions'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { ActivityCard } from '../settings/ActivityCard'
import { Invitations } from './Invitations'
import './Members.css'
import { useIsShared, useSession } from '../auth/session'
import { t } from '../../i18n'

const ROLES: Role[] = ['owner', 'admin', 'analyst', 'reader']

export function MembersPage({ company }: { company: Company }) {
  const shared = useIsShared()
  // Fuera de la lista: si el propietario se quita su propio rol, la lista
  // desaparece, pero el aviso de lo que ha pasado se queda.
  const [done, setDone] = useState<string | null>(null)
  const api = useApi()
  const manages = canManageMembers(company)
  // Hasta tener la lista no sale lo de debajo: si no, bajaría de golpe al llegar.
  const members = useQuery({ queryKey: ['members', company.id], queryFn: () => api.listMembers(company.id), enabled: manages })

  return (
    <>
      <PageHeader title={t('Miembros')}>
        <p>{t('Quién tiene acceso a {company} y con qué rol.', { company: company.name })}</p>
      </PageHeader>

      <div className="stack">
        {done && <p role="status" className="notice">{done}</p>}

        {manages
          ? members.isPending ? <Loading shape="page" text={t('Cargando miembros…')} /> : (
            <>
              <MemberList company={company} onDone={setDone} />
              {!trialEnded(company) && <AnalystsImport company={company} onDone={setDone} />}
              <Invitations company={company} onDone={setDone} />
            </>
          )
          : (
            <p className="notice">
              {t('Solo el propietario de la empresa ve y gestiona sus miembros. Tu rol es {role}.', { role: ROLE_LABELS[company.role] })}
            </p>
          )}

        {!(manages && members.isPending) && canViewActivity(company) && <ActivityCard key={`activity-${company.id}`} company={company} />}
        {!(manages && members.isPending) && !shared && <LeaveCompany company={company} />}
      </div>
    </>
  )
}

/** El ajuste de la empresa «Los analistas pueden importar» (D47 a D49). */
function AnalystsImport({ company, onDone }: { company: Company, onDone: (text: string | null) => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  // Lo elegido, mientras se guarda: la casilla cambia en el mismo clic. Si no se
  // guarda, vuelve a lo que dice la empresa.
  const [chosen, setChosen] = useState<boolean | null>(null)
  const change = useMutation({
    mutationFn: (allowed: boolean) => api.updateCompany(company.id, { analysts_can_import: allowed }),
    onMutate: () => onDone(null),
    onSettled: () => setChosen(null),
    onSuccess: (updated) => {
      onDone(updated.analysts_can_import
        ? t('Los analistas ya pueden importar.')
        : t('Los analistas ya no pueden importar.'))
      // La respuesta ya es la empresa con el ajuste nuevo: se usa al momento, para que
      // la casilla no vuelva atrás mientras se vuelve a pedir la lista.
      queryClient.setQueryData<Company[]>(['companies'], (companies) =>
        companies?.map((c) => (c.id === updated.id ? updated : c)))
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
    },
  })
  const checked = chosen ?? company.analysts_can_import

  return (
    <SplitCard titleId="analysts-import" title={t('Importar datos')}
               description={t('Quién puede traer archivos de ventas a la empresa.')}>
      <label className="check">
        <input type="checkbox" checked={checked} disabled={change.isPending}
               aria-describedby="analysts-import-hint"
               onChange={(e) => { setChosen(e.target.checked); change.mutate(e.target.checked) }} />
        <span>{t('Los analistas pueden importar')}</span>
      </label>
      <p id="analysts-import-hint" className="muted small">
        {t('Podrán importar archivos y confirmar o descartar cargas, con los perfiles que ya tiene la empresa. No podrán revertir cargas ni crear o corregir perfiles: eso sigue siendo cosa del propietario y de los administradores.')}
      </p>
      <ErrorMessage error={change.error} />
    </SplitCard>
  )
}

function MemberList({ company, onDone }: { company: Company, onDone: (text: string | null) => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const members = useQuery({ queryKey: ['members', company.id], queryFn: () => api.listMembers(company.id) })
  const me = useSession()?.user
  const [removing, setRemoving] = useState<Member | null>(null)
  const [changing, setChanging] = useState<{ member: Member, role: Role } | null>(null)

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['members', company.id] })

  const changeRole = useMutation({
    mutationFn: ({ member, role }: { member: Member, role: Role }) =>
      api.changeMemberRole(company.id, member.user_id, role),
    onMutate: () => onDone(null),
    onSuccess: (updated) => {
      setChanging(null)
      onDone(t('{name} ahora es {role}.', { name: updated.display_name, role: ROLE_LABELS[updated.role] }))
      void refresh()
      // Su propio rol cambia lo que puede hacer en toda la aplicación.
      if (updated.user_id === me?.id) void queryClient.invalidateQueries({ queryKey: ['companies'] })
    },
  })

  const remove = useMutation({
    mutationFn: (member: Member) => api.removeMember(company.id, member.user_id),
    onMutate: () => onDone(null),
    onSuccess: (_, member) => {
      setRemoving(null)
      onDone(t('{name} ya no es miembro de la empresa.', { name: member.display_name }))
      void refresh()
    },
  })

  if (members.isPending) return <Loading shape="rows" text={t('Cargando miembros…')} />
  if (members.isError) return <ErrorMessage error={members.error} />

  return (
    <section className="stack-sm members">
      <div className="table-wrap">
        <table className="table table-records records-wide">
          <caption className="visually-hidden">{t('Miembros')}</caption>
          <thead>
            <tr>
              <th scope="col">{t('Nombre')}</th>
              <th scope="col">{t('Email')}</th>
              <th scope="col">{t('Rol')}</th>
              <th scope="col">{t('Desde@@fecha de alta')}</th>
              <th scope="col"><span className="visually-hidden">{t('Acciones')}</span></th>
            </tr>
          </thead>
          <tbody>
            {members.data.map((member) => {
              const isMe = member.user_id === me?.id
              return (
                <tr key={member.user_id}>
                  <td className="cell-title">
                    {member.display_name}
                    {isMe && <span className="muted">{' '}{t('(tú)')}</span>}
                  </td>
                  <td>{member.email}</td>
                  <td className="cell-wide">
                    <select className="select" aria-label={t('Rol de {name}', { name: member.display_name })}
                            value={member.role} disabled={changeRole.isPending}
                            onChange={(e) => { changeRole.reset(); setChanging({ member, role: e.target.value as Role }) }}>
                      {ROLES.map((role) => <option key={role} value={role}>{ROLE_LABELS[role]}</option>)}
                    </select>
                  </td>
                  <td className="muted" data-label={t('Desde@@fecha de alta')}>{formatDateTime(member.joined_at, company.timezone)}</td>
                  <td className="cell-action">
                    {!isMe && (
                      <button type="button" className="btn btn-danger btn-sm"
                              aria-label={t('Quitar a {name}', { name: member.display_name })}
                              onClick={() => { remove.reset(); setRemoving(member) }}>
                        {t('Quitar')}
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="muted small">
        {t('Para dejar de ser propietario, antes tiene que haber otra persona con ese rol: la empresa nunca se queda sin propietario.')}
      </p>

      {/* Elegir no es decidir: con el teclado se pasa por todos los roles (D135). */}
      {changing && (
        <ConfirmDialog
          title={t('¿Cambiar el rol de {name}?', { name: changing.member.display_name })}
          confirmLabel={t('Cambiar el rol')}
          safe
          busy={changeRole.isPending}
          error={changeRole.error}
          onConfirm={() => changeRole.mutate(changing)}
          onCancel={() => { setChanging(null); changeRole.reset() }}
        >
          <p>{t('Pasará de {before} a {after}.', {
            before: ROLE_LABELS[changing.member.role], after: ROLE_LABELS[changing.role],
          })}{' '}{ROLE_NOTES[changing.role]}</p>
          {changing.member.user_id === me?.id && <p>{t('Es tu propio rol: puede que ya no puedas volver a cambiarlo tú.')}</p>}
        </ConfirmDialog>
      )}

      {removing && (
        <ConfirmDialog
          title={t('Quitar a {name} de la empresa', { name: removing.display_name })}
          confirmLabel={t('Quitar de la empresa')}
          busy={remove.isPending}
          error={remove.error}
          onConfirm={() => remove.mutate(removing)}
          onCancel={() => { setRemoving(null); remove.reset() }}
        >
          <p>
            {t('{name} ({email}) dejará de tener acceso a {company} en cuanto vuelva a usar la aplicación. Su cuenta no se borra: puedes volver a invitarle.',
              { name: removing.display_name, email: removing.email, company: company.name })}
          </p>
        </ConfirmDialog>
      )}
    </section>
  )
}

function LeaveCompany({ company }: { company: Company }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [confirming, setConfirming] = useState(false)

  const leave = useMutation({
    mutationFn: () => api.leaveCompany(company.id),
    onSuccess: async () => {
      localStorage.removeItem(SELECTED_COMPANY_KEY)
      await queryClient.invalidateQueries({ queryKey: ['companies'] })
      navigate('/')
    },
  })

  return (
    <SplitCard titleId="leave-company" title={t('Salir de la empresa')}
               description={t('Dejarás de tener acceso a {company}. Para volver, tendrán que invitarte de nuevo.', { company: company.name })}>
      <div>
        <button type="button" className="btn btn-danger" onClick={() => { leave.reset(); setConfirming(true) }}>
          {t('Salir de la empresa')}
        </button>
      </div>

      {confirming && (
        <ConfirmDialog
          title={t('Salir de {company}', { company: company.name })}
          confirmLabel={t('Salir de la empresa')}
          busy={leave.isPending}
          error={leave.error}
          onConfirm={() => leave.mutate()}
          onCancel={() => { setConfirming(false); leave.reset() }}
        >
          <p>{t('Dejarás de ver sus datos y no podrás volver salvo que te inviten de nuevo.')}</p>
        </ConfirmDialog>
      )}
    </SplitCard>
  )
}
