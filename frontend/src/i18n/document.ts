/** Lo que está fuera de React y también cambia con el idioma: `<html lang>`, el título, la
 * descripción y el manifiesto con el que se instala (D117). */

import { language, onLanguageChange, t } from './index'

export function describeDocument(): void {
  const lang = language()
  document.documentElement.lang = lang
  document.title = t('InsightFlow: análisis de ventas y clientes')
  document.querySelector('meta[name="description"]')?.setAttribute('content',
    t('Análisis de ventas y clientes para tiendas físicas y online, a partir del CSV o Excel que ya exporta tu programa.'))
  document.querySelector('link[rel="manifest"]')?.setAttribute('href',
    lang === 'es' ? '/manifest.webmanifest' : `/manifest.${lang}.webmanifest`)
}

/** Lo pone ahora y cada vez que cambie. */
export function followLanguage(): () => void {
  describeDocument()
  return onLanguageChange(describeDocument)
}
