/**
 * «Ayuda» (D98): las dudas frecuentes por grupos, un filtro y el contacto.
 * Es pública (`/ayuda`) y también está dentro de cada empresa (`/empresas/:id/ayuda`).
 * El texto está en `content.ts`.
 */

import { useId, useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import { PageHeader } from '../../components/PageHeader'
import { ChevronDownIcon } from '../../components/icons'
import { helpGroups } from './content'
import { filterHelp } from './helpSearch'
import './Help.css'
import { t, tx, useLanguage } from '../../i18n'

/** A quién escribir (VITE_CONTACT_EMAIL, como en la presentación, T53). Sin ella, no hay enlace. */
const CONTACT_EMAIL: string | null = import.meta.env.VITE_CONTACT_EMAIL?.trim() || null

const subject = () => t('Ayuda con InsightFlow')

type Props = {
  /** La dirección de contacto; por defecto, la de `.env`. Se cambia en las pruebas. */
  contactEmail?: string | null
  /** Encima del título, para quien no ha entrado: la marca, que lleva al inicio. */
  back?: ReactNode
}

export function HelpPage({ contactEmail = CONTACT_EMAIL, back }: Props) {
  const [query, setQuery] = useState('')
  const language = useLanguage()
  // eslint-disable-next-line react-hooks/exhaustive-deps -- los textos cambian con el idioma.
  const groups = useMemo(() => filterHelp(helpGroups, query), [query, language])
  const id = useId()
  const mailto = contactEmail ? `mailto:${contactEmail}?subject=${encodeURIComponent(subject())}` : null

  return (
    <div className="help">
      <PageHeader title={t('Ayuda')} back={back}>
        <p>{t('Las dudas más frecuentes, por temas.')}</p>
      </PageHeader>

      <div className="field help-search">
        <label htmlFor={`${id}-search`}>{t('Buscar en las dudas')}</label>
        <input id={`${id}-search`} type="search" className="input" value={query}
               onChange={(event) => setQuery(event.target.value)} autoComplete="off" />
      </div>

      <section className="help-contact" aria-labelledby={`${id}-contact`}>
        <h2 id={`${id}-contact`}>{t('¿No encuentras tu duda?')}</h2>
        {contactEmail && mailto ? (
          <>
            <p>
              {tx('Escribe a <b>{email}</b> y cuéntanos qué estabas haciendo y qué ves en pantalla.',
                  { email: contactEmail, b: (text) => <strong>{text}</strong> })}
            </p>
            <a className="btn btn-secondary" href={mailto}>{t('Escribir por correo')}</a>
          </>
        ) : (
          <p>{t('Escribe a quien te dio acceso a InsightFlow.')}</p>
        )}
      </section>

      {groups.length === 0 && (
        <p role="status" className="notice">{t('No hay dudas que coincidan con «{query}».', { query: query.trim() })}</p>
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
    </div>
  )
}

/** La misma página para quien no ha entrado (`/ayuda`): sin el marco de la empresa, con su propio margen. */
export function PublicHelpPage() {
  return (
    <main className="help-public">
      <HelpPage back={<Link to="/" className="brand"><BrandMark /><span>InsightFlow</span></Link>} />
    </main>
  )
}
