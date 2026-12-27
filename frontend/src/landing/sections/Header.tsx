import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import { LanguageSelector } from '../../i18n/LanguageSelector'
import { nav } from '../content'
import { MainAction, type Contact } from '../MainAction'
import { t } from '../../i18n'

export function Header(contact: Contact) {
  return (
    <header className="lp-header">
      <div className="lp-wrap">
        <div className="brand"><BrandMark /><span>InsightFlow</span></div>
        <nav aria-label={t('Apartados de la página')}>
          {nav.map(({ href, label }) => <a key={href} href={href}>{label}</a>)}
        </nav>
        <div className="lp-header-actions">
          <LanguageSelector short />
          <Link to="/entrar" className="btn btn-secondary">{t('Entrar')}</Link>
          {(contact.signupOpen || contact.contactEmail) && <MainAction {...contact} className="btn-primary" />}
        </div>
      </div>
    </header>
  )
}
