/** Entrar con email y contraseña (D33). Enlaza a crear una cuenta solo si el registro está abierto (D94). */

import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { CurrentUser } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { asSentence } from '../../format'
import { AuthLayout } from './AuthLayout'
import { SecondStepForm } from './SecondStepForm'
import { needsSecondStep } from './session'
import { useSignupOpen } from './signup'
import { t, tx } from '../../i18n'

export function LoginPage({ onLoggedIn }: { onLoggedIn: (user: CurrentUser) => void }) {
  const api = useApi()
  const signupOpen = useSignupOpen()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  // El resguardo de la contraseña, mientras falta el código (D95).
  const [challenge, setChallenge] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const login = useMutation({
    mutationFn: () => api.login(email, password),
    onSuccess: (answer) => {
      if (!needsSecondStep(answer)) { onLoggedIn(answer); return }
      setPassword('')
      setNotice(null)
      setChallenge(answer.challenge)
    },
    onError: () => setPassword(''),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    login.mutate()
  }

  if (challenge) {
    return (
      <AuthLayout titleId="login-title">
        <h1 id="login-title">{t('Escribe tu código')}</h1>
        <p className="muted">
          {t('Tu cuenta tiene la verificación en dos pasos: además de la contraseña, pide un código.')}
        </p>
        <SecondStepForm challenge={challenge} onDone={onLoggedIn}
                        onExpired={(message) => { setNotice(message); setChallenge(null) }} />
      </AuthLayout>
    )
  }
  return (
    <AuthLayout titleId="login-title" note={signupOpen
      ? tx('¿No tienes cuenta? <a>Crea la tuya</a>',
           { a: (text) => <Link to="/crear-cuenta" className="touch-link">{text}</Link> })
      : t('¿No tienes cuenta? Las crea el administrador de InsightFlow.')}>
      <h1 id="login-title">{t('Inicia sesión')}</h1>
      <p className="muted">{t('Entra con el email y la contraseña de tu cuenta.')}</p>
      {notice && <p role="status" className="notice">{asSentence(notice)}</p>}
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor="login-email">{t('Email')}</label>
          <input id="login-email" type="email" className="input" autoComplete="username" required
                 value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
        </div>
        <div className="field">
          <label htmlFor="login-password">{t('Contraseña')}</label>
          <input id="login-password" type="password" className="input" autoComplete="current-password"
                 required value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <ErrorMessage error={login.error} />
        <button type="submit" className="btn btn-primary" disabled={login.isPending}>{t('Entrar')}</button>
      </form>
      <p className="small"><Link to="/olvide" className="touch-link">{t('He olvidado mi contraseña')}</Link></p>
      <p className="small"><Link to="/ayuda" className="touch-link">{t('Ayuda y contacto')}</Link></p>
    </AuthLayout>
  )
}
