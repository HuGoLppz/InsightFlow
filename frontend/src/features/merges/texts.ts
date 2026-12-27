/** Los textos de los clientes y productos repetidos (D118). */

import type { CodeKind, MergeSuggestion } from '../../api/types'
import { labels, options } from '../../i18n'

export const KINDS: { id: CodeKind, label: string }[] = options([
  { id: 'customer', label: 'Clientes' },
  { id: 'product', label: 'Productos' },
], 'label')

export const REASONS: Record<MergeSuggestion['reason'], string> = labels({
  same_name: 'El mismo nombre, escrito de otra forma',
  similar_name: 'Un nombre casi igual',
  same_code: 'El mismo código, escrito de otra forma',
  same_email: 'El mismo correo',
})

export const TEXTS: Record<CodeKind, Record<
  'howAlike' | 'noneAlike' | 'incomplete' | 'repeated' | 'main' | 'hint', string>> = {
  customer: labels({
    howAlike: 'Clientes cuyo código solo cambia en mayúsculas, espacios o ceros a la izquierda, o que comparten correo.',
    noneAlike: 'No hay clientes parecidos sin revisar.',
    incomplete: 'Hay tantos clientes que no se han podido mirar todos. Puedes unir los que falten a mano.',
    repeated: 'Cliente repetido',
    main: 'Cliente con el que te quedas',
    hint: 'Escribe parte de su código y elígelo.',
  }),
  product: labels({
    howAlike: 'Productos con el mismo nombre salvo mayúsculas, tildes, espacios o signos, o con una letra o el orden de las palabras distintos.',
    noneAlike: 'No hay productos parecidos sin revisar.',
    incomplete: 'Hay tantos productos que solo se han mirado los más vendidos. Puedes unir los que falten a mano.',
    repeated: 'Producto repetido',
    main: 'Producto con el que te quedas',
    hint: 'Escribe parte de su código o de su nombre y elígelo.',
  }),
}

export function codeLabel(code: string, name: string | null): string {
  return name ? `${name} (${code})` : code
}
