/** Ctrl+K (⌘K en un Mac) abre el buscador desde cualquier pantalla de la empresa. */

import { useEffect, useRef } from 'react'

export function useSearchShortcut(onShortcut: () => void) {
  const action = useRef(onShortcut)
  useEffect(() => { action.current = onShortcut })
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || event.key.toLowerCase() !== 'k') return
      event.preventDefault()           // El navegador tiene el suyo para su barra de búsqueda.
      action.current()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])
}
