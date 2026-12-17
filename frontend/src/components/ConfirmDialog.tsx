/**
 * Ventana de confirmación para acciones que no se pueden deshacer (T29).
 *
 * Usa `<dialog>` del navegador: abierta con `showModal`, bloquea el resto de la
 * página, guarda el foco dentro y se cierra con Escape.
 */

import { useEffect, useId, useRef, type ReactNode } from 'react'
import { ErrorMessage } from './ErrorMessage'

type Props = {
  title: string
  children: ReactNode
  confirmLabel: string
  busy: boolean
  error: Error | null
  onConfirm: () => void
  onCancel: () => void
}

export function ConfirmDialog({ title, children, confirmLabel, busy, error, onConfirm, onCancel }: Props) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const dialog = ref.current
    if (!dialog || dialog.open) return
    // jsdom (los tests) no tiene showModal: se abre como ventana normal.
    if (typeof dialog.showModal === 'function') dialog.showModal()
    else dialog.setAttribute('open', '')
  }, [])

  return (
    <dialog ref={ref} className="dialog" aria-labelledby={titleId}
            onCancel={(e) => { e.preventDefault(); if (!busy) onCancel() }}>
      <h2 id={titleId}>{title}</h2>
      <div className="dialog-body">{children}</div>
      <ErrorMessage error={error} />
      <div className="dialog-actions">
        <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={busy} autoFocus>
          Cancelar
        </button>
        <button type="button" className="btn btn-danger-solid" onClick={onConfirm} disabled={busy}>
          {confirmLabel}
        </button>
      </div>
    </dialog>
  )
}
