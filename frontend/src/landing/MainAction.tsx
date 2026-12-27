/**
 * El botón principal: con el registro abierto (D94), crear una cuenta de prueba; si no, pedir
 * una demo por correo o, sin correo configurado, entrar.
 */

import { Link } from 'react-router'
import { demo, signup } from './content'
import { t } from '../i18n'

/** Lo que decide qué ofrece la página. */
export type Contact = { contactEmail: string | null, signupOpen: boolean }

export function MainAction({ contactEmail, signupOpen, className }: Contact & { className: string }) {
  if (signupOpen) return <Link to="/crear-cuenta" className={`btn ${className}`}>{signup.label}</Link>
  if (!contactEmail) return <Link to="/entrar" className={`btn ${className}`}>{t('Entrar')}</Link>
  const query = `subject=${encodeURIComponent(demo.subject)}&body=${encodeURIComponent(demo.body)}`
  return <a href={`mailto:${contactEmail}?${query}`} className={`btn ${className}`}>{demo.label}</a>
}
