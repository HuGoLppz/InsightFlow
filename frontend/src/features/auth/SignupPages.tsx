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
import { legalReady } from '../legal/legal'
import { MIN_PASSWORD_LENGTH, passwordHint } from './password'
import { endSession } from './session'
import { t, tx } from '../../i18n'

function SignupCard({ title, children }: { title: string, children: ReactNode }) {
  return (
    <AuthLayout titleId="signup-title"
                note={tx('¿Ya tienes cuenta? <a>Inicia sesión</a>',
                         { a: (text) => <Link to="/entrar" className="touch-link">{text}</Link> })}>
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
      <SignupCard title={t('Revisa tu correo')}>
        <p role="status">
          {tx('Hemos enviado un mensaje a {email}. Abre su enlace para confirmar la cuenta: caduca en 3 días.',
              { email: <span className="session-email">{email}</span> })}
        </p>
        <p className="muted small">{t('Si no llega en unos minutos, mira en el correo no deseado.')}</p>
        <p className="small">
          <button type="button" className="link-button touch-link" onClick={() => signUp.reset()}>
            {t('Corregir el email o volver a pedirlo')}
          </button>
        </p>
      </SignupCard>
    )
  }
  return (
    <SignupCard title={t('Crea tu cuenta')}>
      <p className="muted">{t('Pruébalo 30 días con tus ventas. Después podrás seguir consultándolas.')}</p>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="signup-name">{t('Tu nombre')}</label>
          <input id="signup-name" className="input" autoComplete="name" required maxLength={200}
                 value={name} onChange={(e) => setName(e.target.value)} autoFocus />
        </div>
        <div className="field">
          <label htmlFor="signup-email">{t('Email')}</label>
          <input id="signup-email" type="email" className="input" autoComplete="username" required
                 value={email} onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="signup-password">{t('Elige una contraseña')}</label>
          <input id="signup-password" type="password" className="input" autoComplete="new-password" required
                 minLength={MIN_PASSWORD_LENGTH} aria-describedby="signup-password-hint"
                 value={password} onChange={(e) => setPassword(e.target.value)} />
          <span id="signup-password-hint" className="field-hint">{passwordHint()}</span>
        </div>
        {legalReady && (
          <p className="muted small">
            {tx('Al crear la cuenta aceptas las <a>condiciones de uso</a>. Cómo se tratan tus datos está en la <b>política de privacidad</b>.', {
              a: (text) => <Link to="/condiciones" target="_blank">{text}</Link>,
              b: (text) => <Link to="/privacidad" target="_blank">{text}</Link>,
            })}
          </p>
        )}
        <ErrorMessage error={signUp.error} />
        <button type="submit" className="btn btn-primary" disabled={signUp.isPending}>{t('Crear mi cuenta')}</button>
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
      <SignupCard title={t('Confirma tu cuenta')}>
        <p>{t('Este enlace está incompleto: cópialo entero desde el correo que te enviamos.')}</p>
      </SignupCard>
    )
  }
  const expired = confirm.error instanceof ApiError && confirm.error.status === 404
  return (
    <SignupCard title={t('Confirma tu cuenta')}>
      <p className="muted">{t('Escribe la contraseña que elegiste al crearla. Tus 30 días de prueba empiezan ahora.')}</p>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="confirm-password">{t('Contraseña')}</label>
          <input id="confirm-password" type="password" className="input" autoComplete="current-password" required
                 value={password} onChange={(e) => setPassword(e.target.value)} autoFocus />
          <span className="field-hint">
            {tx('Si no la recuerdas o no la elegiste tú, <a>vuelve a crear la cuenta</a>.',
                { a: (text) => <Link to="/crear-cuenta">{text}</Link> })}
          </span>
        </div>
        <ErrorMessage error={confirm.error} />
        {expired && <p className="small"><Link to="/crear-cuenta" className="touch-link">{t('Pedir otro enlace')}</Link></p>}
        <button type="submit" className="btn btn-primary" disabled={confirm.isPending}>{t('Confirmar y entrar')}</button>
      </form>
    </SignupCard>
  )
}
