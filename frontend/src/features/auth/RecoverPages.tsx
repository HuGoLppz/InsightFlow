/**
 * «He olvidado mi contraseña» (D60): pedir el enlace y elegir otra contraseña.
 *
 * Son páginas públicas. La respuesta al pedir el enlace es la misma exista o no la
 * cuenta. El token del enlace llega detrás de «#», que no se envía a ningún servidor.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import { useApi } from '../../api/context'
import { ErrorMessage } from '../../components/ErrorMessage'
import { AuthLayout } from './AuthLayout'
import { MIN_PASSWORD_LENGTH, passwordHint } from './password'
import { endSession } from './session'
import { t, tx } from '../../i18n'

function PublicCard({ title, children }: { title: string, children: ReactNode }) {
  return (
    <AuthLayout titleId="recover-title"
                note={<Link to="/entrar" className="touch-link">{t('Volver a iniciar sesión')}</Link>}>
      <h1 id="recover-title">{title}</h1>
      {children}
    </AuthLayout>
  )
}

export function ForgotPasswordPage() {
  const api = useApi()
  const [email, setEmail] = useState('')
  const ask = useMutation({ mutationFn: () => api.forgotPassword(email) })

  function submit(event: FormEvent) {
    event.preventDefault()
    ask.mutate()
  }

  if (ask.isSuccess) {
    return (
      <PublicCard title={t('Revisa tu correo')}>
        <p role="status">
          {tx('Si hay una cuenta con el email {email}, le hemos enviado un enlace para elegir otra contraseña. Caduca en una hora.',
              { email: <span className="session-email">{email}</span> })}
        </p>
        <p className="muted small">{t('Si no llega en unos minutos, mira en el correo no deseado y vuelve a pedirlo.')}</p>
      </PublicCard>
    )
  }
  return (
    <PublicCard title={t('¿Has olvidado tu contraseña?')}>
      <p className="muted">{t('Te enviaremos un enlace para elegir otra.')}</p>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="forgot-email">{t('Email')}</label>
          <input id="forgot-email" type="email" className="input" autoComplete="username" required
                 value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
        </div>
        <ErrorMessage error={ask.error} />
        <button type="submit" className="btn btn-primary" disabled={ask.isPending}>{t('Enviar el enlace')}</button>
      </form>
    </PublicCard>
  )
}

export function ResetPasswordPage() {
  const api = useApi()
  const queryClient = useQueryClient()
  const token = useLocation().hash.slice(1)
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [mismatch, setMismatch] = useState(false)
  const reset = useMutation({
    mutationFn: () => api.resetPassword(token, password),
    // La API ha cerrado todas las sesiones de la cuenta: también la de este navegador.
    onSuccess: () => endSession(queryClient),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    setMismatch(password !== repeat)
    if (password === repeat) reset.mutate()
  }

  if (token === '') {
    return (
      <PublicCard title={t('Elige otra contraseña')}>
        <p>{t('Este enlace está incompleto: cópialo entero desde el correo que te enviamos.')}</p>
      </PublicCard>
    )
  }
  if (reset.isSuccess) {
    return (
      <PublicCard title={t('Contraseña cambiada')}>
        <p role="status">{t('Ya puedes entrar con la contraseña nueva. Se han cerrado todas tus sesiones.')}</p>
      </PublicCard>
    )
  }
  return (
    <PublicCard title={t('Elige otra contraseña')}>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="reset-new">{t('Contraseña nueva')}</label>
          <input id="reset-new" type="password" className="input" autoComplete="new-password" required
                 minLength={MIN_PASSWORD_LENGTH} aria-describedby="reset-hint"
                 value={password} onChange={(e) => setPassword(e.target.value)} autoFocus />
          <span id="reset-hint" className="field-hint">{passwordHint()}</span>
        </div>
        <div className="field">
          <label htmlFor="reset-repeat">{t('Repite la contraseña nueva')}</label>
          <input id="reset-repeat" type="password" className="input" autoComplete="new-password" required
                 value={repeat} onChange={(e) => setRepeat(e.target.value)} />
        </div>
        <ErrorMessage error={mismatch ? new Error(t('Las dos contraseñas nuevas no coinciden.')) : reset.error} />
        {reset.isError && <p className="small"><Link to="/olvide">{t('Pedir otro enlace')}</Link></p>}
        <button type="submit" className="btn btn-primary" disabled={reset.isPending}>{t('Cambiar contraseña')}</button>
      </form>
    </PublicCard>
  )
}
