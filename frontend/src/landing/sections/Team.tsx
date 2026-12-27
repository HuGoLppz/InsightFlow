import { team } from '../content'
import './Team.css'

export function Team() {
  return (
    <section id="equipo" className="lp-section lp-section-surface" aria-labelledby="equipo-title">
      <div className="lp-wrap lp-columns">
        <div className="lp-head">
          <h2 id="equipo-title">{team.title}</h2>
          <p className="lp-lead">{team.lead}</p>
        </div>
        <dl className="roles">
          {team.roles.map(({ name, can }) => <div key={name}><dt>{name}</dt><dd>{can}</dd></div>)}
        </dl>
      </div>
    </section>
  )
}
