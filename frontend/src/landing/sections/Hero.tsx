import { hero } from '../content'
import { MainAction, type Contact } from '../MainAction'
import { SalesMap } from './SalesMap'
import './Hero.css'

export function Hero(contact: Contact) {
  return (
    <section className="lp-hero lp-shell" aria-labelledby="hero-title">
      <div className="lp-wrap">
        <div className="lp-hero-text">
          <h1 id="hero-title">{hero.title}</h1>
          <p className="lp-lead">{hero.lead}</p>
          <div className="lp-actions">
            <MainAction {...contact} className="lp-btn-solid" />
            <a href={hero.more.href} className="btn lp-btn-line">{hero.more.label}</a>
          </div>
        </div>
        <SalesMap />
      </div>
    </section>
  )
}
