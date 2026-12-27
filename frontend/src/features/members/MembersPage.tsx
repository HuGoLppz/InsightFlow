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
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { ErrorMessage } from '../../components/ErrorMessage'
import { SplitCard } from '../../components/SplitCard'
import { formatDateTime } from '../../format'
import { ROLE_LABELS } from '../../labels'
import { canManageMembers, trialEnded } from '../../permissions'
import { SELECTED_COMPANY_KEY } from '../../selectedCompany'
import { Invitations } from './Invitations'
import './Members.css'
import { useIsShared, useSession } from '../auth/session'

const ROLES: Role[] = ['owner', 'admin', 'analyst', 'reader']

export function MembersPage({ company }: { company: Company }) {
  const shared = useIsShared()
  // Fuera de la lista: si el propietario se quita su propio rol, la lista
  // desaparece, pero el aviso de lo que ha pasado se queda.
  const [done, setDone] = useState<string | null>(null)

  return (
    <>
      <header className="page-header">
        <h1>Miembros</h1>
        <p className="muted">Quién tiene acceso a {company.name} y con qué rol.</p>
      </header>

      <div className="stack">
        {done && <p role="status" className="notice">{done}</p>}

        {canManageMembers(company)
          ? (
            <>
              <MemberList company={company} onDone={setDone} />
              {!trialEnded(company) && <AnalystsImport company={company} onDone={setDone} />}
              <Invitations company={company} onDone={setDone} />
            </>
          )
          : (
            <p className="notice">
              Solo el propietario de la empresa ve y gestiona sus miembros. Tu rol es{' '}
              {ROLE_LABELS[company.role]}.
            </p>
          )}

        {!shared && <LeaveCompany company={company} />}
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
        ? 'Los analistas ya pueden importar.'
        : 'Los analistas ya no pueden importar.')
      // La respuesta ya es la empresa con el ajuste nuevo: se usa al momento, para que
      // la casilla no vuelva atrás mientras se vuelve a pedir la lista.
      queryClient.setQueryData<Company[]>(['companies'], (companies) =>
        companies?.map((c) => (c.id === updated.id ? updated : c)))
      void queryClient.invalidateQueries({ queryKey: ['companies'] })
    },
  })
  const checked = chosen ?? company.analysts_can_import

  return (
    <SplitCard titleId="analysts-import" title="Importar datos"
               description="Quién puede traer archivos de ventas a la empresa.">
      <label className="check">
        <input type="checkbox" checked={checked} disabled={change.isPending}
               aria-describedby="analysts-import-hint"
               onChange={(e) => { setChosen(e.target.checked); change.mutate(e.target.checked) }} />
        <span>Los analistas pueden importar</span>
      </label>
      <p id="analysts-import-hint" className="muted small">
        Podrán importar archivos y confirmar o descartar cargas, con los perfiles que ya tiene la
        empresa. No podrán revertir cargas ni crear o corregir perfiles: eso sigue siendo cosa del
        propietario y de los administradores.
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

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['members', company.id] })

  const changeRole = useMutation({
    mutationFn: ({ member, role }: { member: Member, role: Role }) =>
      api.changeMemberRole(company.id, member.user_id, role),
    onMutate: () => onDone(null),
    onSuccess: (updated) => {
      onDone(`${updated.display_name} ahora es ${ROLE_LABELS[updated.role]}.`)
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
      onDone(`${member.display_name} ya no es miembro de la empresa.`)
      void refresh()
    },
  })

  if (members.isPending) return <p className="muted">Cargando miembros…</p>
  if (members.isError) return <ErrorMessage error={members.error} />

  return (
    <section className="stack-sm members">
      <ErrorMessage error={changeRole.error} />
      <div className="table-wrap">
        <table className="table table-records records-wide">
          <caption className="visually-hidden">Miembros</caption>
          <thead>
            <tr>
              <th scope="col">Nombre</th>
              <th scope="col">Email</th>
              <th scope="col">Rol</th>
              <th scope="col">Desde</th>
              <th scope="col"><span className="visually-hidden">Acciones</span></th>
            </tr>
          </thead>
          <tbody>
            {members.data.map((member) => {
              const isMe = member.user_id === me?.id
              return (
                <tr key={member.user_id}>
                  <td className="cell-title">
                    {member.display_name}
                    {isMe && <span className="muted"> (tú)</span>}
                  </td>
                  <td>{member.email}</td>
                  <td className="cell-wide">
                    <select className="select" aria-label={`Rol de ${member.display_name}`}
                            value={member.role} disabled={changeRole.isPending}
                            onChange={(e) => changeRole.mutate({ member, role: e.target.value as Role })}>
                      {ROLES.map((role) => <option key={role} value={role}>{ROLE_LABELS[role]}</option>)}
                    </select>
                  </td>
                  <td className="muted" data-label="Desde">{formatDateTime(member.joined_at, company.timezone)}</td>
                  <td className="cell-action">
                    {!isMe && (
                      <button type="button" className="btn btn-danger btn-sm"
                              aria-label={`Quitar a ${member.display_name}`}
                              onClick={() => { remove.reset(); setRemoving(member) }}>
                        Quitar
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
        Para dejar de ser propietario, antes tiene que haber otra persona con ese rol: la
        empresa nunca se queda sin propietario.
      </p>

      {removing && (
        <ConfirmDialog
          title={`Quitar a ${removing.display_name} de la empresa`}
          confirmLabel="Quitar de la empresa"
          busy={remove.isPending}
          error={remove.error}
          onConfirm={() => remove.mutate(removing)}
          onCancel={() => { setRemoving(null); remove.reset() }}
        >
          <p>
            {removing.display_name} ({removing.email}) dejará de tener acceso a {company.name} en
            cuanto vuelva a usar la aplicación. Su cuenta no se borra: puedes volver a invitarle.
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
    <SplitCard titleId="leave-company" title="Salir de la empresa"
               description={`Dejarás de tener acceso a ${company.name}. Para volver, tendrán que invitarte de nuevo.`}>
      <div>
        <button type="button" className="btn btn-danger" onClick={() => { leave.reset(); setConfirming(true) }}>
          Salir de la empresa
        </button>
      </div>

      {confirming && (
        <ConfirmDialog
          title={`Salir de ${company.name}`}
          confirmLabel="Salir de la empresa"
          busy={leave.isPending}
          error={leave.error}
          onConfirm={() => leave.mutate()}
          onCancel={() => { setConfirming(false); leave.reset() }}
        >
          <p>Dejarás de ver sus datos y no podrás volver salvo que te inviten de nuevo.</p>
        </ConfirmDialog>
      )}
    </SplitCard>
  )
}
