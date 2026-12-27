/**
 * «Ayuda» (D98): las dudas frecuentes por grupos, un filtro y el contacto.
 * Es pública (`/ayuda`) y también está dentro de cada empresa (`/empresas/:id/ayuda`).
 * El texto está en `content.ts`.
 */

import { useId, useMemo, useState } from 'react'
import { ChevronDownIcon } from '../../components/icons'
import { helpGroups } from './content'
import { filterHelp } from './helpSearch'
import './Help.css'

/** A quién escribir (VITE_CONTACT_EMAIL, como en la presentación, T53). Sin ella, no hay enlace. */
const CONTACT_EMAIL: string | null = import.meta.env.VITE_CONTACT_EMAIL?.trim() || null

const SUBJECT = 'Ayuda con InsightFlow'

type Props = {
  /** La dirección de contacto; por defecto, la de `.env`. Se cambia en las pruebas. */
  contactEmail?: string | null
}

export function HelpPage({ contactEmail = CONTACT_EMAIL }: Props) {
  const [query, setQuery] = useState('')
  const groups = useMemo(() => filterHelp(helpGroups, query), [query])
  const id = useId()
  const mailto = contactEmail ? `mailto:${contactEmail}?subject=${encodeURIComponent(SUBJECT)}` : null

  return (
    <div className="help">
      <header className="page-header">
        <h1>Ayuda</h1>
        <p className="muted">Las dudas más frecuentes, por temas.</p>
      </header>

      <div className="field help-search">
        <label htmlFor={`${id}-search`}>Buscar en las dudas</label>
        <input id={`${id}-search`} type="search" className="input" value={query}
               onChange={(event) => setQuery(event.target.value)} autoComplete="off" />
      </div>

      {groups.length === 0 && (
        <p role="status" className="notice">No hay dudas que coincidan con «{query.trim()}».</p>
      )}

      {groups.map((group, index) => (
        <section key={group.title} className="help-group" aria-labelledby={`${id}-group-${index}`}>
          <h2 id={`${id}-group-${index}`}>{group.title}</h2>
          <div className="help-list">
            {group.items.map((item) => (
              <details key={item.question} className="help-item">
                <summary>{item.question}<ChevronDownIcon /></summary>
                <p>{item.answer}</p>
              </details>
            ))}
          </div>
        </section>
      ))}

      <section className="card help-contact" aria-labelledby={`${id}-contact`}>
        <h2 id={`${id}-contact`}>¿No encuentras tu duda?</h2>
        {contactEmail && mailto ? (
          <>
            <p>Escribe a <strong>{contactEmail}</strong> y cuéntanos qué estabas haciendo y qué ves en pantalla.</p>
            <a className="btn btn-primary" href={mailto}>Escribir por correo</a>
          </>
        ) : (
          <p>Escribe a quien te dio acceso a InsightFlow.</p>
        )}
      </section>
    </div>
  )
}

/** La misma página para quien no ha entrado (`/ayuda`): sin el marco de la empresa, con su propio margen. */
export function PublicHelpPage() {
  return (
    <main className="help-public">
      <HelpPage />
    </main>
  )
}
