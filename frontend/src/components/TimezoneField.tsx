/** La zona horaria de una empresa, con sugerencias al escribir. La que vale es la comprobación de la API. */

import { useId } from 'react'
import { t } from '../i18n'

const TIMEZONES = Intl.supportedValuesOf('timeZone')

// La misma por defecto que la API (D24).
const DEFAULT_TIMEZONE = 'Europe/Madrid'

/** La del dispositivo. «UTC» es lo que dice un servidor o un navegador que la oculta: no es la de una tienda. */
export function ownTimezone(): string {
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone
  return !zone || zone === 'UTC' ? DEFAULT_TIMEZONE : zone
}

export function TimezoneField({ id, value, hint, onChange }: {
  id: string, value: string, hint: string, onChange: (value: string) => void,
}) {
  const list = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{t('Zona horaria')}</label>
      <input id={id} className="input" value={value} required list={list} aria-describedby={`${id}-hint`}
             onChange={(e) => onChange(e.target.value)} />
      <datalist id={list}>
        {TIMEZONES.map((zone) => <option key={zone} value={zone} />)}
      </datalist>
      <span id={`${id}-hint`} className="field-hint">{hint}</span>
    </div>
  )
}
