/** El botón principal: pedir una demo por correo o, si no hay correo configurado, entrar. */

import { Link } from 'react-router'
import { demo } from './content'

export function MainAction({ contactEmail, className }: { contactEmail: string | null, className: string }) {
  if (!contactEmail) return <Link to="/entrar" className={`btn ${className}`}>Entrar</Link>
  const query = `subject=${encodeURIComponent(demo.subject)}&body=${encodeURIComponent(demo.body)}`
  return <a href={`mailto:${contactEmail}?${query}`} className={`btn ${className}`}>{demo.label}</a>
}
