import { ChevronDownIcon } from '../../components/icons'
import { faq } from '../content'
import './Faq.css'

export function Faq() {
  return (
    <section id="dudas" className="lp-section" aria-labelledby="dudas-title">
      <div className="lp-wrap lp-columns">
        <h2 id="dudas-title">{faq.title}</h2>
        <div className="faq">
          {faq.items.map(({ question, answer }) => (
            <details key={question}>
              <summary>{question}<ChevronDownIcon /></summary>
              <p>{answer}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  )
}
