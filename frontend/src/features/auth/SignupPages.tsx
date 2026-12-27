/**
 * Crear una cuenta desde la web (D94): pedirla y confirmarla con el enlace del correo.
 *
 * Son páginas públicas. La respuesta al pedirla es la misma tenga o no cuenta ese email. El
 * token del enlace llega detrás de «#», que no se envía a ningún servidor. Al confirmar se
 * escribe la contraseña que se eligió: así nadie estrena una cuenta que preparó otra persona
 * con su correo.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { ApiError } from '../../api/client'
import { useApi } from '../../api/context'
import { ErrorMessage } from '../../components/ErrorMessage'
import { AuthLayout } from './AuthLayout'
import { MIN_PASSWORD_LENGTH, PASSWORD_HINT } from './password'
import { endSession } from './session'

function SignupCard({ title, children }: { title: string, children: ReactNode }) {
  return (
    <AuthLayout titleId="signup-title"
                note={<>¿Ya tienes cuenta? <Link to="/entrar" className="touch-link">Inicia sesión</Link></>}>
      <h1 id="signup-title">{title}</h1>
      {children}
    </AuthLayout>
  )
}

export function SignupPage() {
  const api = useApi()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const signUp = useMutation({
    mutationFn: () => api.signUp(name, email, password),
    onSuccess: () => setPassword(''),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    signUp.mutate()
  }

  if (signUp.isSuccess) {
    return (
      <SignupCard title="Revisa tu correo">
        <p role="status">
          Hemos enviado un mensaje a <span className="session-email">{email}</span>. Abre su enlace para
          confirmar la cuenta: caduca en 3 días.
        </p>
        <p className="muted small">Si no llega en unos minutos, mira en el correo no deseado.</p>
        <p className="small">
          <button type="button" className="link-button touch-link" onClick={() => signUp.reset()}>
            Corregir el email o volver a pedirlo
          </button>
        </p>
      </SignupCard>
    )
  }
  return (
    <SignupCard title="Crea tu cuenta">
      <p className="muted">Pruébalo 30 días con tus ventas. Después podrás seguir consultándolas.</p>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="signup-name">Tu nombre</label>
          <input id="signup-name" className="input" autoComplete="name" required maxLength={200}
                 value={name} onChange={(e) => setName(e.target.value)} autoFocus />
        </div>
        <div className="field">
          <label htmlFor="signup-email">Email</label>
          <input id="signup-email" type="email" className="input" autoComplete="username" required
                 value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="signup-password">Elige una contraseña</label>
          <input id="signup-password" type="password" className="input" autoComplete="new-password" required
                 minLength={MIN_PASSWORD_LENGTH} aria-describedby="signup-password-hint"
                 value={password} onChange={(e) => setPassword(e.target.value)} />
          <span id="signup-password-hint" className="field-hint">{PASSWORD_HINT}</span>
        </div>
        <ErrorMessage error={signUp.error} />
        <button type="submit" className="btn btn-primary" disabled={signUp.isPending}>Crear mi cuenta</button>
      </form>
    </SignupCard>
  )
}

export function ConfirmSignupPage() {
  const api = useApi()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const token = useLocation().hash.slice(1)
  const [password, setPassword] = useState('')
  const confirm = useMutation({
    mutationFn: () => api.confirmSignup(token, password),
    onSuccess: (user) => {
      // La sesión anterior del navegador, si la había, se olvida.
      endSession(queryClient, user)
      navigate('/', { replace: true })
    },
    onError: () => setPassword(''),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    confirm.mutate()
  }

  if (token === '') {
    return (
      <SignupCard title="Confirma tu cuenta">
        <p>Este enlace está incompleto: cópialo entero desde el correo que te enviamos.</p>
      </SignupCard>
    )
  }
  const expired = confirm.error instanceof ApiError && confirm.error.status === 404
  return (
    <SignupCard title="Confirma tu cuenta">
      <p className="muted">Escribe la contraseña que elegiste al crearla. Tus 30 días de prueba empiezan ahora.</p>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="confirm-password">Contraseña</label>
          <input id="confirm-password" type="password" className="input" autoComplete="current-password" required
                 value={password} onChange={(e) => setPassword(e.target.value)} autoFocus />
          <span className="field-hint">
            Si no la recuerdas o no la elegiste tú, <Link to="/crear-cuenta">vuelve a crear la cuenta</Link>.
          </span>
        </div>
        <ErrorMessage error={confirm.error} />
        {expired && <p className="small"><Link to="/crear-cuenta" className="touch-link">Pedir otro enlace</Link></p>}
        <button type="submit" className="btn btn-primary" disabled={confirm.isPending}>Confirmar y entrar</button>
      </form>
    </SignupCard>
  )
}
