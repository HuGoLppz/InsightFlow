import { BrandMark } from '../../components/BrandMark'
import { closing, signup } from '../content'
import { MainAction, type Contact } from '../MainAction'
import './Closing.css'

export function Closing({ contactEmail, signupOpen }: Contact) {
  const { title, lead } = signupOpen ? signup.closing : contactEmail ? closing : closing.withoutContact
  return (
    <section className="lp-closing lp-on-brand" aria-labelledby="closing-title">
      <BrandMark large />
      <div className="lp-wrap">
        <h2 id="closing-title">{title}</h2>
        <p className="lp-lead">{lead}</p>
        <div className="lp-actions">
          <MainAction contactEmail={contactEmail} signupOpen={signupOpen} className="lp-btn-solid" />
          {/* A la vista, para quien no tiene un programa de correo en ese equipo. */}
          {contactEmail && !signupOpen && <span className="lp-closing-email">{contactEmail}</span>}
        </div>
      </div>
    </section>
  )
}
