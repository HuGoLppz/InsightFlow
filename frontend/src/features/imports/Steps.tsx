/** Los pasos de una importación, a la vista desde elegir el archivo hasta confirmar la carga. */

import { labels, t } from '../../i18n'
import './Import.css'

const STEPS = labels({ file: 'Elegir el archivo', reading: 'Ver qué trae', review: 'Revisar y confirmar' })

export function Steps({ current }: { current: 0 | 1 | 2 }) {
  return (
    <ol className="steps" aria-label={t('Pasos')}>
      {Object.values(STEPS).map((label, index) => (
        <li key={label} aria-current={index === current ? 'step' : undefined}
            className={index < current ? 'step step-done' : 'step'}>
          <span className="step-number" aria-hidden="true">{index + 1}</span>
          <span className="step-name">{label}</span>
        </li>
      ))}
    </ol>
  )
}
