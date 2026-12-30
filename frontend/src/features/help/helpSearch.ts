/** El filtro de «Ayuda» (D98): sin distinguir mayúsculas ni tildes, en la pregunta y en la respuesta. */

import type { HelpGroup } from './content'

export type { HelpGroup, HelpItem } from './content'

/** «Cómo» y «como» son lo mismo para quien busca: se quitan las tildes y se pasa a minúsculas. */
export function normalizeForSearch(text: string): string {
  // En francés hay espacios que no se parten y apóstrofos curvos: al buscar, los corrientes.
  return text.normalize('NFD').replace(/\p{Diacritic}/gu, '').replace(/\s+/g, ' ').replace(/’/g, "'").toLocaleLowerCase('es')
}

/** Los grupos con sus dudas que coinciden; sin grupos vacíos. Sin texto, todo. */
export function filterHelp(groups: HelpGroup[], query: string): HelpGroup[] {
  const needle = normalizeForSearch(query.trim())
  // Desde el principio de una palabra: «iva» no es «activa».
  const matches = (text: string) => ` ${normalizeForSearch(text).replace(/[^\p{L}\p{N}]+/gu, ' ')}`.includes(` ${needle.replace(/[^\p{L}\p{N}]+/gu, ' ').trim()}`)
  if (needle === '') return groups
  return groups
    .map((group) => ({
      ...group,
      items: group.items.filter(({ question, answer }) =>
        matches(`${question} ${answer}`)),
    }))
    .filter((group) => group.items.length > 0)
}
