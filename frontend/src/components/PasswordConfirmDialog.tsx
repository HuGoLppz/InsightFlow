/**
 * Confirmar algo grave con la contraseña y, si hace falta, escribiendo un nombre
 * (D61, D62). Como ConfirmDialog, pero con un formulario.
 */

import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ErrorMessage } from './ErrorMessage'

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
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')

  useEffect(() => {
    const dialog = ref.current
    if (!dialog || dialog.open) return
    // jsdom (los tests) no tiene showModal: se abre como ventana normal.
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '')
  }, [])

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
            <label htmlFor={`${id}-name`}>Escribe «{typeName}» para confirmar</label>
            <input id={`${id}-name`} className="input" autoComplete="off" value={name}
                   onChange={(e) => setName(e.target.value)} />
          </div>
        )}
        <div className="field">
          <label htmlFor={`${id}-password`}>Tu contraseña</label>
          <input id={`${id}-password`} type="password" className="input" autoComplete="current-password"
                 value={password} onChange={(e) => setPassword(e.target.value)} />
        </div>
        <ErrorMessage error={error} />
        <div className="dialog-actions">
          <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={busy}>Cancelar</button>
          <button type="submit" className="btn btn-danger-solid" disabled={!ready || busy}>{confirmLabel}</button>
        </div>
      </form>
    </dialog>
  )
}
