/** El segundo paso al entrar (D95): el código del móvil o uno de recuperación. */

import { useMutation } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { ApiError } from '../../api/client'
import { useApi } from '../../api/context'
import type { CurrentUser } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { CodeField } from './CodeField'
import { t } from '../../i18n'

type Props = {
  /** El resguardo del primer paso. */
  challenge: string
  onDone: (user: CurrentUser) => void
  /** El primer paso ha caducado: hay que volver a escribir la contraseña. */
  onExpired: (message: string) => void
}

export function SecondStepForm({ challenge, onDone, onExpired }: Props) {
  const api = useApi()
  const [code, setCode] = useState('')
  const [recovering, setRecovering] = useState(false)
  const enter = useMutation({
    mutationFn: () => api.loginCode(challenge, code),
    onSuccess: onDone,
    onError: (error) => {
      setCode('')
      if (error instanceof ApiError && error.status === 404) onExpired(error.message)
    },
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    enter.mutate()
  }

  function change() {
    setRecovering(!recovering)
    setCode('')
    enter.reset()
  }

  return (
    <form onSubmit={submit} className="stack" aria-label={t('Segundo paso')}>
      {recovering
        ? (
          <div className="field">
            <label htmlFor="recovery-code">{t('Código de recuperación')}</label>
            <input id="recovery-code" className="input" autoComplete="off" autoCapitalize="characters"
                   spellCheck={false} required autoFocus aria-describedby="recovery-hint"
                   value={code} onChange={(e) => setCode(e.target.value)} />
            <span id="recovery-hint" className="field-hint">
              {t('Uno de los que guardaste al activar la verificación. Cada uno sirve una sola vez.')}
            </span>
          </div>
        )
        : <CodeField id="login-code" value={code} onChange={setCode} />}
      <ErrorMessage error={enter.error} />
      <button type="submit" className="btn btn-primary" disabled={enter.isPending}>{t('Entrar')}</button>
      <div>
        <button type="button" className="link-button touch-link small" onClick={change}>
          {recovering ? t('Usar el código de la aplicación') : t('No tengo el móvil a mano')}
        </button>
      </div>
    </form>
  )
}
