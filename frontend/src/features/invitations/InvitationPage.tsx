/**
 * Aceptar una invitación (D44). Es pública: la abre quien todavía no tiene cuenta.
 *
 * El token llega detrás de «#» (`/invitacion#token`): esa parte de la dirección no
 * se envía a ningún servidor. A la API va en el cuerpo de cada petición.
 *
 * La página no sabe si el email invitado ya tiene cuenta, a propósito: así el enlace
 * no revela quién usa InsightFlow. Por eso ofrece las dos cosas, crear la cuenta o
 * entrar con la que ya hay. Al terminar, la sesión es la de esa cuenta y se entra en
 * la empresa.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { ApiError } from '../../api/client'
import { useApi } from '../../api/context'
import type { CurrentUser, InvitationInfo } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { asSentence, formatDateTime } from '../../format'
import { ROLE_LABELS } from '../../labels'
import { AuthLayout } from '../auth/AuthLayout'
import { MIN_PASSWORD_LENGTH, PASSWORD_HINT } from '../auth/password'
import { SecondStepForm } from '../auth/SecondStepForm'
import { endSession, needsSecondStep } from '../auth/session'
import '../members/Members.css'

export function InvitationPage() {
  const api = useApi()
  const token = useLocation().hash.slice(1)
  const info = useQuery({
    queryKey: ['invitation', token],
    queryFn: () => api.invitationInfo(token),
    enabled: token !== '',
    retry: false,
  })

  return (
    <AuthLayout titleId="invitation-title">
      {token === '' && <Unusable>Este enlace está incompleto: cópialo entero desde el mensaje que te enviaron.</Unusable>}
      {token !== '' && info.isPending && <p className="muted">Cargando la invitación…</p>}
      {info.isError && (
        <Unusable>
          <ErrorMessage error={info.error} />
          <span>Si la necesitas, pide a quien te invitó que te envíe otra.</span>
        </Unusable>
      )}
      {info.data && <Accept token={token} info={info.data} />}
    </AuthLayout>
  )
}

function Unusable({ children }: { children: ReactNode }) {
  return (
    <>
      <h1 id="invitation-title">Invitación</h1>
      <div className="stack">{children}</div>
      <Link to="/" className="btn">Ir a InsightFlow</Link>
    </>
  )
}

type Mode = 'register' | 'login'

function Accept({ token, info }: { token: string, info: InvitationInfo }) {
  const [mode, setMode] = useState<Mode>('register')
  // Si al crear la cuenta resulta que ya existía, se pasa a entrar con ella y se explica.
  const [notice, setNotice] = useState<string | null>(null)
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  function enter(user: CurrentUser) {
    // La sesión anterior del navegador, si la había, se olvida. La empresa la recuerda su página.
    endSession(queryClient, user)
    navigate(`/empresas/${info.company_id}`, { replace: true })
  }

  return (
    <>
      <div>
        <h1 id="invitation-title">Invitación a {info.company_name}</h1>
        <p className="muted">
          Te invitan como {ROLE_LABELS[info.role]} con el email{' '}
          <span className="invitation-email">{info.email}</span>. La invitación caduca el{' '}
          {formatDateTime(info.expires_at, timezone)}.
        </p>
      </div>

      <div className="segmented segmented-fill" role="group" aria-label="¿Tienes cuenta?">
        <button type="button" className="segmented-item" aria-pressed={mode === 'register'}
                onClick={() => { setMode('register'); setNotice(null) }}>
          No tengo cuenta
        </button>
        <button type="button" className="segmented-item" aria-pressed={mode === 'login'}
                onClick={() => { setMode('login'); setNotice(null) }}>
          Ya tengo cuenta
        </button>
      </div>

      {mode === 'register'
        ? <RegisterForm token={token} onDone={enter}
                        onAccountExists={(message) => { setNotice(message); setMode('login') }} />
        : <LoginForm token={token} email={info.email} notice={notice} onNotice={setNotice} onDone={enter} />}
    </>
  )
}

function RegisterForm({ token, onDone, onAccountExists }: {
  token: string
  onDone: (user: CurrentUser) => void
  onAccountExists: (message: string) => void
}) {
  const api = useApi()
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const register = useMutation({
    mutationFn: () => api.registerFromInvitation(token, name, password),
    onSuccess: onDone,
    onError: (error) => {
      if (error instanceof ApiError && error.status === 409) onAccountExists(error.message)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    register.mutate()
  }

  return (
    <form className="stack" aria-label="Crear mi cuenta" onSubmit={submit}>
      <div className="field">
        <label htmlFor="invitation-name">Tu nombre</label>
        <input id="invitation-name" className="input" autoComplete="name" required maxLength={200}
               value={name} onChange={(e) => setName(e.target.value)} autoFocus />
      </div>
      <div className="field">
        <label htmlFor="invitation-new-password">Elige una contraseña</label>
        <input id="invitation-new-password" type="password" className="input" autoComplete="new-password"
               required minLength={MIN_PASSWORD_LENGTH} aria-describedby="invitation-password-hint"
               value={password} onChange={(e) => setPassword(e.target.value)} />
        <span id="invitation-password-hint" className="field-hint">{PASSWORD_HINT}</span>
      </div>
      <ErrorMessage error={register.error instanceof ApiError && register.error.status === 409 ? null : register.error} />
      <button type="submit" className="btn btn-primary" disabled={register.isPending}>Crear mi cuenta y entrar</button>
    </form>
  )
}

function LoginForm({ token, email, notice, onNotice, onDone }: {
  token: string
  email: string
  notice: string | null
  onNotice: (message: string | null) => void
  onDone: (user: CurrentUser) => void
}) {
  const api = useApi()
  const [password, setPassword] = useState('')
  // Con la verificación en dos pasos, la invitación se acepta al dar el código (D95).
  const [challenge, setChallenge] = useState<string | null>(null)
  const accept = useMutation({
    mutationFn: () => api.acceptInvitation(token, password),
    onSuccess: (answer) => {
      if (!needsSecondStep(answer)) { onDone(answer); return }
      setPassword('')
      onNotice(null)
      setChallenge(answer.challenge)
    },
    onError: () => setPassword(''),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    accept.mutate()
  }

  if (challenge) {
    return <SecondStepForm challenge={challenge} onDone={onDone}
                           onExpired={(message) => { onNotice(message); setChallenge(null) }} />
  }
  return (
    <form className="stack" aria-label="Entrar con mi cuenta" onSubmit={submit}>
      {notice && <p role="status" className="notice">{asSentence(notice)}</p>}
      <p className="muted small">
        Entra con la contraseña de <span className="invitation-email">{email}</span>.
      </p>
      <div className="field">
        <label htmlFor="invitation-password">Contraseña</label>
        <input id="invitation-password" type="password" className="input" autoComplete="current-password"
               required value={password} onChange={(e) => setPassword(e.target.value)} autoFocus />
      </div>
      <ErrorMessage error={accept.error} />
      <button type="submit" className="btn btn-primary" disabled={accept.isPending}>Entrar y aceptar</button>
    </form>
  )
}
