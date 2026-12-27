import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import { nav } from '../content'
import { MainAction } from '../MainAction'

export function Header({ contactEmail }: { contactEmail: string | null }) {
  return (
    <header className="lp-header">
      <div className="lp-wrap">
        <div className="brand"><BrandMark /><span>InsightFlow</span></div>
        <nav aria-label="Apartados de la página">
          {nav.map(({ href, label }) => <a key={href} href={href}>{label}</a>)}
        </nav>
        <div className="lp-header-actions">
          <Link to="/entrar" className="btn btn-secondary">Entrar</Link>
          {contactEmail && <MainAction contactEmail={contactEmail} className="btn-primary" />}
        </div>
      </div>
    </header>
  )
}
