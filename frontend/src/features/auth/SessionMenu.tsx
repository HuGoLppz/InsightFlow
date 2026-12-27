/** Quién ha entrado, con las opciones de su cuenta: idioma, contraseña, dos pasos y cerrar la sesión (D33, D95, D119). */

import { useState } from 'react'
import type { CurrentUser } from '../../api/types'
import { ErrorMessage } from '../../components/ErrorMessage'
import { ChevronDownIcon } from '../../components/icons'
import { DeleteAccountDialog } from './DeleteAccountDialog'
import { PasswordDialog } from './PasswordDialog'
import { useSession } from './session'
import { TwoFactorDialog } from './TwoFactorDialog'
import { t } from '../../i18n'
import { useSaveLanguage } from '../../i18n/choice'
import { LanguageSelector } from '../../i18n/LanguageSelector'

const logoutError = () => new Error(t('No se ha podido cerrar la sesión: sigue abierta. Vuelve a intentarlo.'))

/**
 * Con `collapsible` (la barra lateral, donde el alto es justo) las opciones se abren al
 * pulsar en el nombre; los avisos quedan siempre a la vista.
 */
export function SessionMenu({ collapsible = false }: { collapsible?: boolean }) {
  const session = useSession()
  const [changing, setChanging] = useState(false)
  const [twoFactor, setTwoFactor] = useState(false)
  const [done, setDone] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)
  if (!session) return null

  // Activada, también se ofrece si la instalación ya no puede: hay que poder quitarla (D95).
  const offersTwoFactor = !session.user.shared
    && (session.user.two_factor_available || session.user.two_factor_enabled)
  const user = (
    <span className="session-user">
      <strong>{session.user.display_name}</strong>
      <span className="muted session-email">{session.user.email}</span>
    </span>
  )
  const actions = (
    <div className="session-actions">
      <AccountLanguage user={session.user} />
      {!session.user.shared && (
        <button type="button" className="btn btn-ghost btn-sm"
                onClick={() => { setDone(null); setChanging(true) }}>
          {t('Cambiar contraseña')}
        </button>
      )}
      {offersTwoFactor && (
        <button type="button" className="btn btn-ghost btn-sm"
                onClick={() => { setDone(null); setTwoFactor(true) }}>
          {t('Verificación en dos pasos')}
        </button>
      )}
      <button type="button" className="btn btn-ghost btn-sm" onClick={session.logout}
              disabled={session.loggingOut}>
        {t('Cerrar sesión')}
      </button>
      {!session.user.shared && (
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => setDeleting(true)}>
          {t('Borrar mi cuenta')}
        </button>
      )}
    </div>
  )

  return (
    <div className="session-menu">
      {/* Encima de los botones: debajo, la ventana puede cortarlo. */}
      <ErrorMessage error={session.logoutFailed ? logoutError() : null} />
      {done && <p role="status" className="small session-status">{done}</p>}
      {collapsible
        ? <details className="session-details"><summary>{user}<ChevronDownIcon /></summary>{actions}</details>
        : <>{user}{actions}</>}
      {session.user.shared && <p className="muted small">{t('Cuenta compartida: solo consulta.')}</p>}
      {deleting && <DeleteAccountDialog onCancel={() => setDeleting(false)} />}
      {changing && (
        <PasswordDialog onCancel={() => setChanging(false)}
                        onChanged={() => {
                          setChanging(false)
                          setDone(t('Contraseña cambiada. Se han cerrado tus otras sesiones.'))
                        }} />
      )}
      {twoFactor && (
        <TwoFactorDialog user={session.user} onCancel={() => setTwoFactor(false)}
                         onDone={(message) => { setTwoFactor(false); setDone(message) }} />
      )}
    </div>
  )
}

/** El idioma, que se guarda en su cuenta (D119). */
function AccountLanguage({ user }: { user: CurrentUser }) {
  return <LanguageSelector onChoose={useSaveLanguage(user)} />
}

/** La línea de la pantalla de elegir empresa, que no tiene barra lateral. */
export function SessionLine() {
  const session = useSession()
  const [deleting, setDeleting] = useState(false)
  if (!session) return null
  return (
    <>
      <p className="muted small session-line">
        {t('Has entrado como {email}', { email: session.user.email })} ·{' '}
        <button type="button" className="link-button touch-link" onClick={session.logout} disabled={session.loggingOut}>
          {t('Cerrar sesión')}
        </button>
        {!session.user.shared && (
          <>
            {' '}·{' '}
            <button type="button" className="link-button touch-link" onClick={() => setDeleting(true)}>{t('Borrar mi cuenta')}</button>
          </>
        )}
      </p>
      <AccountLanguage user={session.user} />
      <ErrorMessage error={session.logoutFailed ? logoutError() : null} />
      {deleting && <DeleteAccountDialog onCancel={() => setDeleting(false)} />}
    </>
  )
}
