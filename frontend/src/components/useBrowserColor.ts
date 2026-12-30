import { useEffect } from 'react'

/** Con una cabecera petróleo arriba, la barra del navegador del móvil sigue su color, en claro y en oscuro. */
export function useBrowserColor() {
  useEffect(() => {
    const color = document.createElement('meta')
    color.name = 'theme-color'
    const dark = window.matchMedia('(prefers-color-scheme: dark)')
    const paint = () => { color.content = getComputedStyle(document.documentElement).getPropertyValue('--shell').trim() }
    paint()
    // El primero que vale es el que manda: va antes que los de la página.
    document.head.prepend(color)
    dark.addEventListener('change', paint)
    return () => {
      dark.removeEventListener('change', paint)
      color.remove()
    }
  }, [])
}
