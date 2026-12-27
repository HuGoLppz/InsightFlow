/** Para los tests de idioma: busca lo que se haya quedado en español en lo que se ve y se lee. */

import { waitFor } from '@testing-library/react'
import { expect } from 'vitest'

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

// Letras y palabras que el inglés y el francés no usan.
const SPANISH_WORDS = /[ñ¿¡áíóú]|\b(ventas|los|las|del|por|para|sin|días|cliente|clientes|producto|productos|pedidos?|unidades|compra|todos|todas|cada|ver|cargando|importe|tienda|categoría|periodo)\b/i

const READ_ATTRIBUTES = ['aria-label', 'title', 'data-label', 'data-unit', 'placeholder', 'alt']

/** Los textos y atributos en español; `data` son los datos de la API falsa, que no se traducen. */
export function leftovers(container: HTMLElement, data: string[] = []): string[] {
  const found = new Set<string>()
  const check = (text: string) => {
    const rest = data.reduce((left, value) => left.split(value).join(''), text)
    if (SPANISH_WORDS.test(rest)) found.add(text.trim())
  }
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT)
  while (walker.nextNode()) check(walker.currentNode.textContent ?? '')
  for (const element of container.querySelectorAll('*')) {
    for (const name of READ_ATTRIBUTES) check(element.getAttribute(name) ?? '')
  }
  return [...found]
}

/** Espera a que la pantalla tenga sus datos: con `ready` pintado y sin nada a medio cargar. */
export async function settled(container: HTMLElement, ready = 'table') {
  await waitFor(() => {
    expect(container.querySelector(ready)).not.toBeNull()
    expect(container.querySelector('[aria-busy="true"]')).toBeNull()
  })
  await new Promise((resolve) => setTimeout(resolve, 200))
}
