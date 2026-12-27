/**
 * Las páginas de quien aún no ha entrado: iniciar sesión, crear una cuenta, recuperar la
 * contraseña y aceptar una invitación (T51). En el móvil, solo el formulario; donde sobra sitio, a su
 * lado (o encima, en una tablet en vertical) va el panel de la marca.
 */

import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import './Auth.css'

type Props = {
  /** El `id` del título de la página: da nombre a su contenido. */
  titleId: string
  note?: ReactNode
  children: ReactNode
}

export function AuthLayout({ titleId, note, children }: Props) {
  return (
    <div className="auth">
      <main className="auth-page">
        <Link to="/" className="brand auth-brand"><BrandMark /><span>InsightFlow</span></Link>
        <section className="auth-card" aria-labelledby={titleId}>{children}</section>
        {note && <p className="muted small auth-note">{note}</p>}
      </main>
      <aside className="auth-panel" aria-label="Qué es InsightFlow">
        <div className="auth-pitch">
          <p className="auth-headline">Qué se vende, a quién y dónde.</p>
          <p>Ventas, productos, países, clientes y devoluciones, a partir de tus archivos CSV o Excel.</p>
        </div>
        <div className="auth-art"><BrandMark large /></div>
      </aside>
    </div>
  )
}
