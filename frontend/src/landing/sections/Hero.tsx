import { BrandMark } from '../../components/BrandMark'
import { hero } from '../content'
import { MainAction } from '../MainAction'
import { ProductShot } from '../ProductShot'
import './Hero.css'

export function Hero({ contactEmail }: { contactEmail: string | null }) {
  return (
    <section className="lp-hero lp-on-brand" aria-labelledby="hero-title">
      <div className="lp-hero-band"><BrandMark large /></div>
      <div className="lp-wrap">
        <h1 id="hero-title">{hero.title}</h1>
        <p className="lp-lead">{hero.lead}</p>
        <div className="lp-actions">
          <MainAction contactEmail={contactEmail} className="lp-btn-solid" />
          <a href={hero.more.href} className="btn lp-btn-line">{hero.more.label}</a>
        </div>
        <ProductShot name="panel" alt={hero.shotAlt} className="lp-hero-shot" first />
      </div>
    </section>
  )
}
