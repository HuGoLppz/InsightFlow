import { ChevronDownIcon } from '../../components/icons'
import { faq, signup } from '../content'
import './Faq.css'

export function Faq({ signupOpen }: { signupOpen: boolean }) {
  const items = signupOpen ? [...faq.items, ...signup.faq] : [...faq.items, faq.withoutSignup]
  return (
    <section id="dudas" className="lp-section lp-section-line" aria-labelledby="dudas-title">
      <div className="lp-wrap lp-columns">
        <h2 id="dudas-title">{faq.title}</h2>
        <div className="faq">
          {items.map(({ question, answer }) => (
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
