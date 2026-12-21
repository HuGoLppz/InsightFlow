/** Cambiar la contraseña pidiendo la actual; la API cierra las demás sesiones (D33). */

import { useMutation } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { useApi } from '../../api/context'
import { ErrorMessage } from '../../components/ErrorMessage'
import { MIN_PASSWORD_LENGTH, PASSWORD_HINT } from './password'

type Props = { onCancel: () => void, onChanged: () => void }

export function PasswordDialog({ onCancel, onChanged }: Props) {
  const api = useApi()
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [repeat, setRepeat] = useState('')
  const [mismatch, setMismatch] = useState(false)
  const change = useMutation({ mutationFn: () => api.changePassword(current, next), onSuccess: onChanged })

  useEffect(() => {
    const dialog = ref.current
    if (!dialog || dialog.open) return
    // jsdom (los tests) no tiene showModal: se abre como ventana normal.
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '')
  }, [])

  function submit(event: FormEvent) {
    event.preventDefault()
    setMismatch(next !== repeat)
    if (next === repeat) change.mutate()
  }

  const error = mismatch ? new Error('Las dos contraseñas nuevas no coinciden.') : change.error
  return (
    <dialog ref={ref} className="dialog" aria-labelledby={titleId}
            onCancel={(e) => { e.preventDefault(); if (!change.isPending) onCancel() }}>
      <h2 id={titleId}>Cambiar la contraseña</h2>
      <form onSubmit={submit} className="stack">
        <div className="field">
          <label htmlFor={`${titleId}-current`}>Contraseña actual</label>
          <input id={`${titleId}-current`} type="password" className="input" autoComplete="current-password"
                 required value={current} onChange={(e) => setCurrent(e.target.value)} autoFocus />
        </div>
        <div className="field">
          <label htmlFor={`${titleId}-new`}>Contraseña nueva</label>
          <input id={`${titleId}-new`} type="password" className="input" autoComplete="new-password"
                 required minLength={MIN_PASSWORD_LENGTH} aria-describedby={`${titleId}-hint`}
                 value={next} onChange={(e) => setNext(e.target.value)} />
          <span id={`${titleId}-hint`} className="field-hint">{PASSWORD_HINT}</span>
        </div>
        <div className="field">
          <label htmlFor={`${titleId}-repeat`}>Repite la contraseña nueva</label>
          <input id={`${titleId}-repeat`} type="password" className="input" autoComplete="new-password"
                 required value={repeat} onChange={(e) => setRepeat(e.target.value)} />
        </div>
        <p className="muted small">Al cambiarla se cierran tus sesiones en otros navegadores.</p>
        <ErrorMessage error={error} />
        <div className="dialog-actions">
          <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={change.isPending}>
            Cancelar
          </button>
          <button type="submit" className="btn btn-primary" disabled={change.isPending}>
            Cambiar contraseña
          </button>
        </div>
      </form>
    </dialog>
  )
}
