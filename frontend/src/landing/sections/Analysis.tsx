/** Una pregunta de quien lleva una tienda y la pantalla que la contesta. Siempre hay una abierta. */

import { useState } from 'react'
import { analysis } from '../content'
import { ProductShot } from '../ProductShot'
import './Analysis.css'

export function Analysis() {
  const [openId, setOpenId] = useState(analysis.questions[0].id)
  return (
    <section id="analisis" className="lp-section lp-analysis" aria-labelledby="analisis-title">
      <div className="lp-wrap">
        <div className="lp-head">
          <h2 id="analisis-title">{analysis.title}</h2>
          <p className="lp-lead">{analysis.lead}</p>
        </div>
        <ul className="questions">
          {analysis.questions.map(({ id, question, answer, shot, alt }) => {
            const open = id === openId
            return (
              <li key={id} className={open ? 'question question-open' : 'question'}>
                <h3>
                  <button type="button" aria-expanded={open} aria-controls={`respuesta-${id}`}
                          onClick={() => setOpenId(id)}>
                    {question}
                  </button>
                </h3>
                <div id={`respuesta-${id}`} className="question-answer" hidden={!open}>
                  <p>{answer}</p>
                  <ProductShot name={shot} alt={alt} />
                </div>
              </li>
            )
          })}
        </ul>
      </div>
    </section>
  )
}
