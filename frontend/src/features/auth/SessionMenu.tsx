/** Quién ha entrado, con las opciones de cambiar la contraseña y cerrar la sesión (D33). */

import { useState } from 'react'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ChevronDownIcon } from '../../components/icons'
import { DeleteAccountDialog } from './DeleteAccountDialog'
import { PasswordDialog } from './PasswordDialog'
import { useSession } from './session'

const LOGOUT_FAILED = new Error('No se ha podido cerrar la sesión: sigue abierta. Vuelve a intentarlo.')

/**
 * Con `collapsible` (la barra lateral, donde el alto es justo) las opciones se abren al
 * pulsar en el nombre; los avisos quedan siempre a la vista.
 */
export function SessionMenu({ collapsible = false }: { collapsible?: boolean }) {
  const session = useSession()
  const [changing, setChanging] = useState(false)
  const [changed, setChanged] = useState(false)
  const [deleting, setDeleting] = useState(false)
  if (!session) return null

  const user = (
    <span className="session-user">
      <strong>{session.user.display_name}</strong>
      <span className="muted session-email">{session.user.email}</span>
    </span>
  )
  const actions = (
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
  )

  return (
    <div className="session-menu">
      {/* Encima de los botones: debajo, la ventana puede cortarlo. */}
      <ErrorMessage error={session.logoutFailed ? LOGOUT_FAILED : null} />
      {changed && (
        <p role="status" className="small session-status">
          Contraseña cambiada. Se han cerrado tus otras sesiones.
        </p>
      )}
      {collapsible
        ? <details className="session-details"><summary>{user}<ChevronDownIcon /></summary>{actions}</details>
        : <>{user}{actions}</>}
      {session.user.shared && <p className="muted small">Cuenta compartida: solo consulta.</p>}
      {deleting && <DeleteAccountDialog onCancel={() => setDeleting(false)} />}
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
