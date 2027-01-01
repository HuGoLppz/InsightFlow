import { Link } from 'react-router'
import { BrandMark } from '../../components/BrandMark'
import { legalReady } from '../../features/legal/legal'
import { credit, help, nav } from '../content'
import { t } from '../../i18n'

export function Footer() {
  return (
    <footer className="lp-footer lp-shell">
      <div className="lp-wrap">
        <div className="brand"><BrandMark /><span>InsightFlow</span></div>
        <nav aria-label={t('Pie de página')}>
          {nav.map(({ href, label }) => <a key={href} href={href}>{label}</a>)}
          <Link to="/entrar">{t('Entrar')}</Link>
          <Link to={help.href}>{help.label}</Link>
          {legalReady && <Link to="/privacidad">{t('Privacidad')}</Link>}
          {legalReady && <Link to="/condiciones">{t('Condiciones')}</Link>}
        </nav>
        <p>{credit.text}</p>
      </div>
    </footer>
  )
}
