/** Elegir el idioma (D119). Se ve en el menú de la persona, al entrar y en la
 * presentación, que no usa la API: por eso no la usa este componente. */

import { useState } from 'react'
import { ErrorMessage } from '../components/ErrorMessage'
import { ChevronDownIcon } from '../components/icons'
import { chooseLanguage } from './choice'
import { LANGUAGES, t, useLanguage, type Language } from './index'
import './LanguageSelector.css'

type Props = {
  /** Con las dos letras del idioma, donde no cabe su nombre. */
  short?: boolean
  /** Qué hacer con el elegido. Sin sesión, basta con cambiarlo. */
  onChoose?: (language: Language) => Promise<unknown>
}

export function LanguageSelector({ short = false, onChoose = chooseLanguage }: Props) {
  const language = useLanguage()
  const [state, setState] = useState<'ready' | 'changing' | 'failed'>('ready')

  async function choose(next: Language) {
    setState('changing')
    try {
      await onChoose(next)
      setState('ready')
    } catch {
      setState('failed')
    }
  }

  const shown = short ? language.toUpperCase() : LANGUAGES.find(({ id }) => id === language)?.name
  return (
    <div className="language">
      {/* El `select` está encima, transparente: así ocupa lo que lo elegido, no lo más largo. */}
      <div className="language-field">
        <span aria-hidden="true">{shown}</span>
        <ChevronDownIcon />
        <select aria-label={t('Idioma')} value={language} disabled={state === 'changing'}
                onChange={(e) => void choose(e.target.value as Language)}>
          {LANGUAGES.map(({ id, name }) => <option key={id} value={id} lang={id}>{name}</option>)}
        </select>
      </div>
      {state === 'failed' && (
        <ErrorMessage error={new Error(t('No se ha podido cambiar el idioma. Vuelve a intentarlo.'))} />
      )}
    </div>
  )
}
