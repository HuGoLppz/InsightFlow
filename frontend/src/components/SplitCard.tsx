/**
 * Una tarjeta de ajustes: qué es y para qué sirve, y lo que se puede cambiar. Donde cabe,
 * lo primero a la izquierda y lo segundo a la derecha; si no, uno debajo de otro.
 */

import type { ReactNode } from 'react'

type Props = {
  titleId: string
  title: string
  description?: ReactNode
  children: ReactNode
}

export function SplitCard({ titleId, title, description, children }: Props) {
  return (
    <section className="card split-card" aria-labelledby={titleId}>
      <div className="split">
        <div className="split-intro">
          <h2 id={titleId} className="card-title">{title}</h2>
          {description && <p className="muted small">{description}</p>}
        </div>
        <div className="stack split-body">{children}</div>
      </div>
    </section>
  )
}
