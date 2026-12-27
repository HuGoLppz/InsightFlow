/** Para los tests de idioma: busca lo que se haya quedado en español en lo que se ve y se lee. */

/** Señales de español que no salen en inglés ni en francés. */
const SPANISH = /[¿¡ñ]|(?<![\p{L}])(el|los|las|del|para|más|sin|cada|está|estás|hay|tienda|empresa|ventas|archivo|datos|cargas?|ajustes|guardar|añadir|quitar|borrar|pedir|volver)(?![\p{L}])/iu

const ATTRIBUTES = ['aria-label', 'placeholder', 'title', 'alt', 'data-label']

/** Los textos de la página, y de sus atributos, que parecen españoles; sin contar `data`. */
export function spanishLeft(root: Element = document.body, data: (string | RegExp)[] = []): string[] {
  const texts: string[] = []
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  while (walker.nextNode()) texts.push(walker.currentNode.textContent ?? '')
  for (const element of root.querySelectorAll('*')) {
    for (const name of ATTRIBUTES) texts.push(element.getAttribute(name) ?? '')
  }
  return texts.filter((text) => SPANISH.test(data.reduce<string>((left, known) => left.replaceAll(known, ''), text)))
}
