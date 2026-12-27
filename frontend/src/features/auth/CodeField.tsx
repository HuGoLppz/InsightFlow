/** El campo para el código de 6 cifras de la aplicación del móvil (D95). */

import { t } from '../../i18n'

type Props = { id: string, value: string, onChange: (code: string) => void }

export function CodeField({ id, value, onChange }: Props) {
  return (
    <div className="field">
      <label htmlFor={id}>{t('Código de 6 cifras')}</label>
      <input id={id} className="input code-input" inputMode="numeric" autoComplete="one-time-code" required
             autoFocus aria-describedby={`${id}-hint`} value={value}
             // Algunas aplicaciones lo enseñan partido, «123 456»: al pegarlo así también vale.
             onChange={(e) => onChange(e.target.value.replace(/\D/g, '').slice(0, 6))} />
      <span id={`${id}-hint`} className="field-hint">{t('Lo enseña tu aplicación de códigos y cambia cada 30 segundos.')}</span>
    </div>
  )
}
