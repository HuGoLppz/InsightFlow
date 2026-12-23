/** Quién ha entrado, con las opciones de cambiar la contraseña y cerrar la sesión (D33). */

import { useState } from 'react'
import { ErrorMessage } from '../../components/ErrorMessage'
import { DeleteAccountDialog } from './DeleteAccountDialog'
import { PasswordDialog } from './PasswordDialog'
import { useSession } from './session'

const LOGOUT_FAILED = new Error('No se ha podido cerrar la sesión: sigue abierta. Vuelve a intentarlo.')

export function SessionMenu() {
  const session = useSession()
  const [changing, setChanging] = useState(false)
  const [changed, setChanged] = useState(false)
  const [deleting, setDeleting] = useState(false)
  if (!session) return null

  return (
    <div className="session-menu">
      <span className="sidebar-label">Sesión</span>
      <strong className="session-name">{session.user.display_name}</strong>
      <span className="muted small session-email">{session.user.email}</span>
      {/* Encima de los botones: debajo, la ventana puede cortarlo. */}
      <ErrorMessage error={session.logoutFailed ? LOGOUT_FAILED : null} />
      <div className="session-actions">
        {!session.user.shared && (
          <button type="button" className="btn btn-ghost btn-sm"
                  onClick={() => { setChanged(false); setChanging(true) }}>
            Cambiar contraseña
          </button>
        )}
        <button type="button" className="btn btn-ghost btn-sm" onClick={session.logout}
                disabled={session.loggingOut}>
          Cerrar sesión
        </button>
        {!session.user.shared && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setDeleting(true)}>
            Borrar mi cuenta
          </button>
        )}
      </div>
      {session.user.shared && <p className="muted small session-status">Cuenta compartida: solo consulta.</p>}
      {deleting && <DeleteAccountDialog onCancel={() => setDeleting(false)} />}
      {changed && (
        <p role="status" className="small session-status">
          Contraseña cambiada. Se han cerrado tus otras sesiones.
        </p>
      )}
      {changing && (
        <PasswordDialog onCancel={() => setChanging(false)}
                        onChanged={() => { setChanging(false); setChanged(true) }} />
      )}
    </div>
  )
}

/** La línea de la pantalla de elegir empresa, que no tiene barra lateral. */
export function SessionLine() {
  const session = useSession()
  const [deleting, setDeleting] = useState(false)
  if (!session) return null
  return (
    <>
      <p className="muted small session-line">
        Has entrado como {session.user.email} ·{' '}
        <button type="button" className="link-button" onClick={session.logout} disabled={session.loggingOut}>
          Cerrar sesión
        </button>
        {!session.user.shared && (
          <>
            {' '}·{' '}
            <button type="button" className="link-button" onClick={() => setDeleting(true)}>Borrar mi cuenta</button>
          </>
        )}
      </p>
      <ErrorMessage error={session.logoutFailed ? LOGOUT_FAILED : null} />
      {deleting && <DeleteAccountDialog onCancel={() => setDeleting(false)} />}
    </>
  )
}
