/** Lo demás que hace, sin pantallas: una frase o dos por cada cosa. */

import { extras } from '../content'
import './Extras.css'

export function Extras() {
  return (
    <section id="mas" className="lp-section" aria-labelledby="mas-title">
      <div className="lp-wrap">
        <div className="lp-head">
          <h2 id="mas-title">{extras.title}</h2>
        </div>
        <ul className="extras">
          {extras.items.map(({ title, text }) => <li key={title}><h3>{title}</h3><p>{text}</p></li>)}
        </ul>
      </div>
    </section>
  )
}
