/** El logo de InsightFlow (T52): el mismo dibujo en la aplicación y en los iconos del navegador. */

import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import page from '../../index.html?raw'
import favicon from '../../public/favicon.svg?raw'
import { BrandMark } from './BrandMark'

const publicFiles = Object.keys(import.meta.glob('../../public/*', { query: '?url' }))
  .map((path) => path.replace('../../public', ''))

function drawing(svg: Element | null) {
  return svg?.querySelector('path')?.getAttribute('d')
}

describe('BrandMark', () => {
  it('es decorativo: el nombre lo pone el texto que lo acompaña', () => {
    const { container } = render(<BrandMark />)
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
  })

  it('dibuja lo mismo que el icono de la pestaña', () => {
    const { container } = render(<BrandMark />)
    const icon = new DOMParser().parseFromString(favicon, 'image/svg+xml')
    expect(drawing(container.querySelector('svg'))).toBeTruthy()
    expect(drawing(icon.documentElement)).toBe(drawing(container.querySelector('svg')))
  })

  it('en grande usa el dibujo completo, no el simplificado', () => {
    const small = render(<BrandMark />).container
    const large = render(<BrandMark large />).container
    expect(drawing(large.querySelector('svg'))).toBeTruthy()
    expect(drawing(large.querySelector('svg'))).not.toBe(drawing(small.querySelector('svg')))
  })
})

describe('index.html', () => {
  it('enlaza el icono de la pestaña, el de los navegadores antiguos y el del móvil, y los tres existen', () => {
    const doc = new DOMParser().parseFromString(page, 'text/html')
    const icons = [...doc.querySelectorAll('link[rel="icon"], link[rel="apple-touch-icon"]')]
      .map((link) => link.getAttribute('href'))
    expect(icons.sort()).toEqual(['/apple-touch-icon.png', '/favicon.ico', '/favicon.svg'])
    expect(publicFiles).toEqual(expect.arrayContaining(icons))
  })
})
