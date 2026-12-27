/** Para los tests de idiomas: lo que se ha quedado en español en una pantalla pintada en otro. */

import { waitFor } from '@testing-library/react'
import { expect } from 'vitest'

// Letras y palabras que el inglés y el francés no usan.
const SPANISH = /[ñ¿¡áíóú]|\b(ventas|los|las|del|por|para|sin|días|cliente|clientes|producto|productos|pedidos?|unidades|compra|todos|todas|cada|ver|cargando|importe|tienda|categoría|periodo)\b/i

const ATTRIBUTES = ['aria-label', 'title', 'data-label', 'data-unit', 'placeholder', 'alt']

/** Los textos y atributos en español; `data` son los datos de la API falsa, que no se traducen. */
export function leftovers(container: HTMLElement, data: string[] = []): string[] {
  const found = new Set<string>()
  const check = (text: string) => {
    const rest = data.reduce((left, value) => left.split(value).join(''), text)
    if (SPANISH.test(rest)) found.add(text.trim())
  }
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT)
  while (walker.nextNode()) check(walker.currentNode.textContent ?? '')
  for (const element of container.querySelectorAll('*')) {
    for (const name of ATTRIBUTES) check(element.getAttribute(name) ?? '')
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
