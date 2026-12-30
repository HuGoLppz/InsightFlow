import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import { LanguageSelector } from '../../i18n/LanguageSelector'
import { nav } from '../content'
import { MainAction, type Contact } from '../MainAction'
import { useCurrentSection } from '../useCurrentSection'
import { t } from '../../i18n'

export function Header(contact: Contact) {
  const current = useCurrentSection(nav.map(({ href }) => href))
  return (
    <header className="lp-header lp-shell">
      <div className="lp-wrap">
        <div className="brand"><BrandMark /><span>InsightFlow</span></div>
        <nav aria-label={t('Apartados de la página')}>
          {nav.map(({ href, label }) => (
            <a key={href} href={href} aria-current={href === current ? 'location' : undefined}>{label}</a>
          ))}
        </nav>
        <div className="lp-header-actions">
          <LanguageSelector short />
          <Link to="/entrar" className="btn lp-btn-line">{t('Entrar')}</Link>
          {(contact.signupOpen || contact.contactEmail) && <MainAction {...contact} className="lp-btn-solid lp-header-main" />}
        </div>
      </div>
    </header>
  )
}
