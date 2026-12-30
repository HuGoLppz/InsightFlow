/** La lista a un lado y lo elegido al otro, y las piezas que comparten las fichas (D132). */

import { useEffect, type ReactNode } from 'react'
import { Link } from 'react-router'
import { useScreen } from '../../components/useScreen'
import type { Figure } from './figures'
import './Picked.css'

/**
 * `detail` solo se pinta en el ordenador; en lo demás, lo elegido es otra página. `compared`, los
 * que se están comparando, ocupa su sitio, y sin sitio al lado va encima de la lista.
 */
export function ListAndDetail({ list, detail: picked, compared }: {
  list: ReactNode, detail: ReactNode, compared?: ReactNode,
}) {
  const wide = useScreen() === 'desktop'
  const detail = compared || picked
  const beside = wide && Boolean(detail)
  return (
    <div className={beside ? 'duo duo-beside' : 'duo'}>
      {!wide && compared}
      <div className="duo-list">{list}</div>
      {beside && <div className="duo-detail">{detail}</div>}
    </div>
  )
}

/** Un nombre de la lista. Responde toda su fila. */
export function PickLink({ to, current, onPick, children }: {
  to: string, current: boolean, onPick?: () => void, children: ReactNode,
}) {
  return <Link to={to} className="pick-link" onClick={onPick} aria-current={current ? 'true' : undefined}>{children}</Link>
}

/** Lo elegido. En su propia página el nombre ya es el título. */
export function PickedPanel({ name, code, alone = false, busy, children }: {
  name: string, code?: ReactNode, alone?: boolean, busy?: boolean, children: ReactNode,
}) {
  useEffect(() => {
    if (alone) window.scrollTo?.(0, 0)
  }, [alone])
  return (
    <section aria-label={name} aria-busy={busy} className={alone ? 'picked picked-alone' : 'picked'}>
      {(!alone || code) && (
        <header className="picked-head">
          {!alone && <h3>{name}</h3>}
          {code && <p className="muted small">{code}</p>}
        </header>
      )}
      {children}
    </section>
  )
}


export function Figures({ figures }: { figures: Figure[] }) {
  return (
    <dl className="picked-figures">
      {figures.map(({ label, value, note }) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}{note && <small>{note}</small>}</dd>
        </div>
      ))}
    </dl>
  )
}
