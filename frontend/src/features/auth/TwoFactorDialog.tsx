/**
 * Activar o desactivar la verificación en dos pasos (D95). Las dos cosas piden la contraseña.
 *
 * Activarla son tres pasos: la contraseña, leer el QR y escribir un primer código, y guardar
 * los códigos de recuperación, que no se vuelven a enseñar.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { useApi } from '../../api/context'
import type { CurrentUser, TwoFactorSetup } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { useModal } from '../../components/useModal'
import { CodeField } from './CodeField'
import { ME } from './session'
import { t, tn, tx } from '../../i18n'

type Props = {
  user: CurrentUser
  onCancel: () => void
  /** Con lo que ha pasado, para decirlo. */
  onDone: (message: string) => void
}

export function TwoFactorDialog({ user, onCancel, onDone }: Props) {
  const ref = useModal()
  const titleId = useId()
  // Tal como estaba al abrir: al activarla, faltan por guardar los códigos.
  const [wasEnabled] = useState(user.two_factor_enabled)
  const [setup, setSetup] = useState<TwoFactorSetup | null>(null)
  const [codes, setCodes] = useState<string[] | null>(null)

  return (
    <dialog ref={ref} className="dialog" aria-labelledby={titleId}
            // Con los códigos en pantalla, Escape no cierra: no se vuelven a ver.
            onCancel={(e) => { e.preventDefault(); if (!codes) onCancel() }}>
      <h2 id={titleId}>{t('Verificación en dos pasos')}</h2>
      {wasEnabled && (
        <Disable codesLeft={user.recovery_codes_left} onCancel={onCancel}
                 onDone={() => onDone(t('Verificación en dos pasos desactivada.'))} />
      )}
      {!wasEnabled && !setup && <AskPassword onCancel={onCancel} onReady={setSetup} />}
      {!wasEnabled && setup && !codes && <FirstCode setup={setup} onCancel={onCancel} onEnabled={setCodes} />}
      {codes && (
        <RecoveryCodes codes={codes}
                       onSaved={() => onDone(t('Verificación en dos pasos activada. Se han cerrado tus otras sesiones.'))} />
      )}
    </dialog>
  )
}

function PasswordForm({ children, label, danger = false, busy, error, onSubmit, onCancel }: {
  children: ReactNode
  label: string
  danger?: boolean
  busy: boolean
  error: Error | null
  onSubmit: (password: string) => void
  onCancel: () => void
}) {
  const id = useId()
  const [password, setPassword] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    onSubmit(password)
  }

  return (
    <form onSubmit={submit} className="stack">
      <div className="dialog-body">{children}</div>
      <div className="field">
        <label htmlFor={id}>{t('Tu contraseña')}</label>
        <input id={id} type="password" className="input" autoComplete="current-password" required
               value={password} onChange={(e) => setPassword(e.target.value)} />
      </div>
      <ErrorMessage error={error} />
      <div className="dialog-actions">
        <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={busy}>{t('Cancelar')}</button>
        <button type="submit" className={danger ? 'btn btn-danger-solid' : 'btn btn-primary'} disabled={busy}>
          {label}
        </button>
      </div>
    </form>
  )
}

function AskPassword({ onReady, onCancel }: { onReady: (setup: TwoFactorSetup) => void, onCancel: () => void }) {
  const api = useApi()
  const begin = useMutation({ mutationFn: api.setupTwoFactor, onSuccess: onReady })
  return (
    <PasswordForm label={t('Continuar')} busy={begin.isPending} error={begin.error} onSubmit={begin.mutate}
                  onCancel={onCancel}>
      <p>
        {t('Al entrar, además de la contraseña, escribirás un código que enseña tu móvil. Así, quien averigüe tu contraseña no puede entrar.')}
      </p>
      <p>
        {t('Necesitas una aplicación de códigos en el móvil, como Google Authenticator, Microsoft Authenticator o la de tu gestor de contraseñas.')}
      </p>
    </PasswordForm>
  )
}

function FirstCode({ setup, onEnabled, onCancel }: {
  setup: TwoFactorSetup
  onEnabled: (codes: string[]) => void
  onCancel: () => void
}) {
  const api = useApi()
  const queryClient = useQueryClient()
  const [code, setCode] = useState('')
  const enable = useMutation({
    mutationFn: () => api.enableTwoFactor(code),
    onSuccess: ({ recovery_codes }) => {
      onEnabled(recovery_codes)
      void queryClient.invalidateQueries({ queryKey: ME })
    },
    onError: () => setCode(''),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    enable.mutate()
  }

  return (
    <form onSubmit={submit} className="stack">
      <div className="dialog-body">
        <p>{t('Lee este código con la aplicación de tu móvil:')}</p>
        <img src={setup.qr} className="qr-code" alt={t('Código QR para la aplicación de códigos')} />
        <p className="small">
          {tx('¿No puedes leerlo? Escribe esta clave en la aplicación: {key}',
              { key: <code className="secret-key">{setup.secret.replace(/(.{4})(?=.)/g, '$1 ')}</code> })}
        </p>
      </div>
      <CodeField id="first-code" value={code} onChange={setCode} />
      <ErrorMessage error={enable.error} />
      <div className="dialog-actions">
        <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={enable.isPending}>
          {t('Cancelar')}
        </button>
        <button type="submit" className="btn btn-primary" disabled={enable.isPending}>{t('Activar')}</button>
      </div>
    </form>
  )
}

function RecoveryCodes({ codes, onSaved }: { codes: string[], onSaved: () => void }) {
  const [copy, setCopy] = useState<'copied' | 'failed' | null>(null)

  async function copyAll() {
    try {
      await navigator.clipboard.writeText(codes.join('\n'))
      setCopy('copied')
    } catch {
      setCopy('failed')
    }
  }

  return (
    <div className="stack">
      <div className="dialog-body">
        <p>{tx('<b>Ya está activada.</b> Guarda estos códigos de recuperación fuera del móvil.', { b: (text) => <strong>{text}</strong> })}</p>
        <p>
          {t('Si pierdes el móvil, entrarás con uno de ellos. Cada uno sirve una sola vez, y no se vuelven a enseñar.')}
        </p>
      </div>
      <ul className="recovery-codes" aria-label={t('Códigos de recuperación')}>
        {codes.map((code) => <li key={code}><code>{code}</code></li>)}
      </ul>
      {copy && (
        <p role="status" className="small">
          {copy === 'copied' ? t('Códigos copiados.') : t('No se pudieron copiar: apúntalos a mano.')}
        </p>
      )}
      <div className="dialog-actions">
        <button type="button" className="btn btn-secondary" onClick={() => void copyAll()}>{t('Copiar los códigos')}</button>
        <button type="button" className="btn btn-primary" onClick={onSaved}>{t('Ya los he guardado')}</button>
      </div>
    </div>
  )
}

function Disable({ codesLeft, onDone, onCancel }: { codesLeft: number, onDone: () => void, onCancel: () => void }) {
  const api = useApi()
  const queryClient = useQueryClient()
  const disable = useMutation({
    mutationFn: api.disableTwoFactor,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ME })
      onDone()
    },
  })
  return (
    <PasswordForm label={t('Desactivar')} danger busy={disable.isPending} error={disable.error} onSubmit={disable.mutate}
                  onCancel={onCancel}>
      <p>{t('Está activada: para entrar hacen falta tu contraseña y un código del móvil.')}</p>
      <p>
        {tn('Te queda {n} código de recuperación. Para tener otros 10, o si cambias de móvil, desactívala y vuelve a activarla.',
            'Te quedan {n} códigos de recuperación. Para tener otros 10, o si cambias de móvil, desactívala y vuelve a activarla.',
            { n: codesLeft })}
      </p>
      <p>{t('Si la desactivas, bastará con tu contraseña.')}</p>
    </PasswordForm>
  )
}
