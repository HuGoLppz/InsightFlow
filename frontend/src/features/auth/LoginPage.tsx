/** Entrar con email y contraseña (D33). No hay registro: se entra con una invitación o las crea un script. */

import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useApi } from '../../api/context'
import type { CurrentUser } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { BrandMark } from '../../components/icons'

export function LoginPage({ onLoggedIn }: { onLoggedIn: (user: CurrentUser) => void }) {
  const api = useApi()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const login = useMutation({
    mutationFn: () => api.login(email, password),
    onSuccess: onLoggedIn,
    onError: () => setPassword(''),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    login.mutate()
  }

  return (
    <main className="auth-page">
      <div className="auth-brand"><BrandMark /><span>InsightFlow</span></div>
      <section className="card auth-card" aria-labelledby="login-title">
        <h1 id="login-title">Inicia sesión</h1>
        <p className="muted">Entra con el email y la contraseña de tu cuenta.</p>
        <form onSubmit={submit} className="stack">
          <div className="field">
            <label htmlFor="login-email">Email</label>
            <input id="login-email" type="email" className="input" autoComplete="username" required
                   value={email} onChange={(e) => setEmail(e.target.value)} autoFocus />
          </div>
          <div className="field">
            <label htmlFor="login-password">Contraseña</label>
            <input id="login-password" type="password" className="input" autoComplete="current-password"
                   required value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <ErrorMessage error={login.error} />
          <button type="submit" className="btn btn-primary" disabled={login.isPending}>Entrar</button>
        </form>
        <p className="small"><Link to="/olvide">He olvidado mi contraseña</Link></p>
      </section>
      <p className="muted small auth-note">
        ¿No tienes cuenta? Las crea el administrador de InsightFlow.
      </p>
    </main>
  )
}
