/**
 * Ventana de confirmación para acciones que no se pueden deshacer (T29).
 *
 * Usa `<dialog>` del navegador: abierta con `showModal`, bloquea el resto de la
 * página, guarda el foco dentro y se cierra con Escape.
 */

import { useId, type ReactNode } from 'react'
import { ErrorMessage } from './ErrorMessage'
import { useModal } from './useModal'
import { t } from '../i18n'

type Props = {
  title: string
  children: ReactNode
  confirmLabel: string
  busy: boolean
  error: Error | null
  onConfirm: () => void
  onCancel: () => void
  /** Lo que se confirma no borra nada: el botón no va en rojo. */
  safe?: boolean
}

export function ConfirmDialog({ title, children, confirmLabel, busy, error, onConfirm, onCancel, safe = false }: Props) {
  const ref = useModal()
  const titleId = useId()

  return (
    <dialog ref={ref} className="dialog" aria-labelledby={titleId}
            onCancel={(e) => { e.preventDefault(); if (!busy) onCancel() }}>
      <h2 id={titleId}>{title}</h2>
      <div className="dialog-body">{children}</div>
      <ErrorMessage error={error} />
      <div className="dialog-actions">
        <button type="button" className="btn btn-secondary" onClick={onCancel} disabled={busy} autoFocus>
          {t('Cancelar')}
        </button>
        <button type="button" className={safe ? 'btn btn-primary' : 'btn btn-danger-solid'} onClick={onConfirm} disabled={busy}>
          {confirmLabel}
        </button>
      </div>
    </dialog>
  )
}
