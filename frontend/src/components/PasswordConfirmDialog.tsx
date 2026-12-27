/**
 * Confirmar algo grave con la contraseña y, si hace falta, escribiendo un nombre
 * (D61, D62). Como ConfirmDialog, pero con un formulario.
 */

import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { ErrorMessage } from './ErrorMessage'
import { useModal } from './useModal'
import { t } from '../i18n'

type Props = {
  title: string
  children: ReactNode
  confirmLabel: string
  /** El nombre que hay que escribir para confirmar. */
  typeName?: string
  busy: boolean
  error: Error | null
  onConfirm: (password: string, name: string) => void
  onCancel: () => void
}

export function PasswordConfirmDialog({ title, children, confirmLabel, typeName, busy, error,
                                        onConfirm, onCancel }: Props) {
  const ref = useModal()
  const id = useId()
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    onConfirm(password, name)
  }

  const ready = password !== '' && (typeName === undefined || name.trim() === typeName)
  return (
    <dialog ref={ref} className="dialog" aria-labelledby={id}
            onCancel={(e) => { e.preventDefault(); if (!busy) onCancel() }}>
      <h2 id={id}>{title}</h2>
      <div className="dialog-body">{children}</div>
      <form className="stack" onSubmit={submit}>
        {typeName !== undefined && (
          <div className="field">
            <label htmlFor={`${id}-name`}>{t('Escribe «{name}» para confirmar', { name: typeName })}</label>
            <input id={`${id}-name`} className="input" autoComplete="off" value={name}
                   onChange={(e) => setName(e.target.value)} />
          </div>
        )}
        <div className="field">
          <label htmlFor={`${id}-password`}>{t('Tu contraseña')}</label>
          <input id={`${id}-password`} type="password" className="input" autoComplete="current-password"
                 value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <ErrorMessage error={error} />
        <div className="dialog-actions">
          <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={busy}>{t('Cancelar')}</button>
          <button type="submit" className="btn btn-danger-solid" disabled={!ready || busy}>{confirmLabel}</button>
        </div>
      </form>
    </dialog>
  )
}
