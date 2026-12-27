import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import { credit, help, nav } from '../content'
import { t } from '../../i18n'

export function Footer() {
  return (
    <footer className="lp-footer">
      <div className="lp-wrap">
        <div className="brand"><BrandMark /><span>InsightFlow</span></div>
        <nav aria-label={t('Pie de página')}>
          {nav.map(({ href, label }) => <a key={href} href={href}>{label}</a>)}
          <Link to="/entrar">{t('Entrar')}</Link>
          <Link to={help.href}>{help.label}</Link>
        </nav>
        <p className="muted small">
          {credit.before}<a href={credit.href}>{credit.label}</a>{credit.after}
        </p>
      </div>
    </footer>
  )
}
